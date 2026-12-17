// Disposable Windows SDK probe. No shell, external addresses or model runtime.
#define WIN32_LEAN_AND_MEAN
#include <winsock2.h>
#include <ws2tcpip.h>
#include <windows.h>
#include <sddl.h>
#include <winternl.h>
#include <string>
#include <cstdio>
#pragma comment(lib,"ntdll.lib")
extern "C" NTSTATUS NTAPI NtQueryInformationToken(HANDLE,TOKEN_INFORMATION_CLASS,PVOID,ULONG,PULONG);
struct Attribute {
    UNICODE_STRING name;
    USHORT type,reserved;
    ULONG flags,count;
    ULONG64* values;
};
struct Attributes {
    USHORT version,reserved;
    ULONG count;
    Attribute* attrs;
};
// This build rejects TokenIsLessPrivilegedAppContainer (87). Verify the
// kernel token opt-out attribute, never just the requested creation flags.
DWORD restricted(HANDLE token) {
    alignas(void*) BYTE data[16384]{};
    ULONG bytes=0;
    auto status=NtQueryInformationToken(token,TokenSecurityAttributes,data,sizeof(data),&bytes);
    printf("nt=%lx ",status);
    if(status!=0 || bytes<sizeof(Attributes)) return 0;
    auto info=(Attributes*)data;
    if(info->version!=1 || info->count>bytes/sizeof(Attribute)) return 0;
    for(ULONG i=0;i<info->count;i++){
        auto& a=info->attrs[i];
        std::wstring key(a.name.Buffer,a.name.Length/2);
        if(key==L"WIN://NOALLAPPPKG" && a.type==2 && a.count==1 && a.values[0]==1) return 1;

    }
    return 0;
}
#include <vector>
#include <thread>
#include <future>
#include <psapi.h>
#include <ws2spi.h>
#include <chrono>
#pragma comment(lib,"advapi32.lib")
#pragma comment(lib,"ws2_32.lib")
using std::wstring;

void require(bool ok, const char* what) {
    if (!ok) { fprintf(stderr, "%s error=%lu\n", what, GetLastError()); ExitProcess(2); }
}

wstring image(HANDLE process) {
    wchar_t path[MAX_PATH];
    DWORD size = MAX_PATH;
    require(QueryFullProcessImageNameW(process,0,path,&size)!=0,"image");
    return path;
}

DWORD access_file(const wchar_t* name, bool write=false) {
    HANDLE h=CreateFileW(name,write?GENERIC_WRITE:GENERIC_READ,
        FILE_SHARE_READ|FILE_SHARE_WRITE,nullptr,OPEN_EXISTING,0,nullptr);
    if(h==INVALID_HANDLE_VALUE) return GetLastError();
    char b=0;
    DWORD n=0;
    bool ok=write || (ReadFile(h,&b,1,&n,nullptr) && n==1 && b=='X');
    CloseHandle(h);
    return ok?0:ERROR_INVALID_DATA;
}

int send_local(int family, int type, unsigned short port) {
    SOCKET s=socket(family,type,0);
    if(s==INVALID_SOCKET) return WSAGetLastError();
    sockaddr_in v4{};
    v4.sin_family=AF_INET;
    v4.sin_addr.s_addr=htonl(INADDR_LOOPBACK);
    v4.sin_port=htons(port);
    sockaddr_in6 v6{};
    v6.sin6_family=AF_INET6;
    v6.sin6_addr=in6addr_loopback;
    v6.sin6_port=htons(port);
    bool ipv4=family==AF_INET;
    auto addr=ipv4?(sockaddr*)&v4:(sockaddr*)&v6;
    // Synthetic A query sent only to an ephemeral local collector.
    const char query[]="\x12\x34\x01\x00\x00\x01\x00\x00\x00\x00\x00\x00"
                       "\x03mlw\x07invalid\x00\x00\x01\x00\x01";
    int n=sizeof(query)-1;
    int status=connect(s,addr,ipv4?sizeof(v4):sizeof(v6));
    if(!status && type==SOCK_STREAM) {
        unsigned short size=htons((unsigned short)n);
        status=send(s,(char*)&size,2,0)==2?0:-1;
    }
    if(!status) status=send(s,query,n,0)==n?0:-1;
    int error=status?WSAGetLastError():0;
    closesocket(s);
    return error;
}

void spawn(const wstring& path, const char* key, bool hold) {
    STARTUPINFOW si{};
    si.cb=sizeof(si);
    PROCESS_INFORMATION pi{};
    wstring cmd=L"\""+path+(hold?L"\" wait":L"\" exit");
    if(!CreateProcessW(path.c_str(),cmd.data(),nullptr,nullptr,FALSE,DETACHED_PROCESS,
                       nullptr,nullptr,&si,&pi)) {
        printf("%s=%lu ",key,GetLastError());
        return;
    }
    printf("%s=0 %s_pid=%lu ",key,key,pi.dwProcessId);
    if(!hold) require(WaitForSingleObject(pi.hProcess,2000)==0,"child wait");
    CloseHandle(pi.hThread);
    CloseHandle(pi.hProcess);
}

unsigned long long process_cpu() {
    FILETIME created{}, exited{}, kernel{}, user{};
    require(GetProcessTimes(GetCurrentProcess(),&created,&exited,&kernel,&user)!=0,"process times");
    return ((static_cast<unsigned long long>(kernel.dwHighDateTime)<<32) | kernel.dwLowDateTime)
         + ((static_cast<unsigned long long>(user.dwHighDateTime)<<32) | user.dwLowDateTime);
}

size_t private_commit() {
    PROCESS_MEMORY_COUNTERS_EX counters{};
    require(GetProcessMemoryInfo(GetCurrentProcess(),
            reinterpret_cast<PROCESS_MEMORY_COUNTERS*>(&counters),sizeof(counters))!=0,"private commit");
    return counters.PrivateUsage;
}

int probe(wchar_t** argv) {
    LARGE_INTEGER ready;
    QueryPerformanceCounter(&ready);
    printf("entry=%lld ",ready.QuadPart);
    if(wstring(argv[1])==L"idle") {
        printf("pid=%lu input=%lu ready\n",GetCurrentProcessId(),access_file(L"input"));
        fflush(stdout);
        Sleep(15000);
        return 0;
    }
    if(wstring(argv[1])==L"load") {
        using namespace std::chrono;
        auto stop=steady_clock::time_point{};
        std::promise<void> started;
        auto gate=started.get_future().share();
        std::vector<std::thread> threads;
        for(int i=0;i<8;i++)
            threads.emplace_back([gate,&stop] {gate.wait();while(steady_clock::now()<stop) YieldProcessor();});
        const auto begin=steady_clock::now();
        const auto cpu=process_cpu();
        stop=begin+seconds(10);
        started.set_value();
        for(auto& thread:threads) thread.join();
        const double elapsed=duration<double,std::milli>(steady_clock::now()-begin).count();
        printf("work_ms=%.3f process_cpu_ms=%.3f ",elapsed,(process_cpu()-cpu)/10000.);
        printf("pid=%lu input=%lu threads=8 ready\n",GetCurrentProcessId(),access_file(L"input"));
        fflush(stdout);
        Sleep(15000);
        return 0;
    }
    printf("pid=%lu input=%lu input_write=%lu file=%lu file_write=%lu secret=%lu ",
        GetCurrentProcessId(),access_file(L"input"),access_file(L"input",true),
        access_file(L"private"),access_file(L"private",true),access_file(L"secret"));
    HKEY reg{};
    auto err=RegOpenKeyExW(HKEY_CURRENT_USER,(L"Software\\"+wstring(argv[2])).c_str(),0,
                           KEY_QUERY_VALUE,&reg);
    printf("registry=%ld ",err);
    if(!err) RegCloseKey(reg);
    HANDLE event=OpenEventW(EVENT_MODIFY_STATE,FALSE,argv[2]);
    printf("event=%lu ",event?0:GetLastError());
    if(event) CloseHandle(event);
    spawn(L".\\private.exe","host",false);
    if(wstring(argv[1])==L"diag") {
        HANDLE file=CreateFileW(L"python312.dll",GENERIC_READ|GENERIC_EXECUTE,FILE_SHARE_READ,
                                 nullptr,OPEN_EXISTING,0,nullptr);
        printf("runtime_open=%lu ",file==INVALID_HANDLE_VALUE?GetLastError():0);
        if(file!=INVALID_HANDLE_VALUE) {
            HANDLE section=CreateFileMappingW(file,nullptr,PAGE_READONLY|SEC_IMAGE,0,0,nullptr);
            printf("image_section=%lu ",section?0:GetLastError());
            if(section) {
                void* mapped=MapViewOfFile(section,FILE_MAP_READ,0,0,0);
                printf("image_view=%lu ",mapped?0:GetLastError());
                if(mapped) UnmapViewOfFile(mapped);
                CloseHandle(section);
            }
            CloseHandle(file);
        }
        HMODULE unresolved=LoadLibraryExW(L"python312.dll",nullptr,
            LOAD_LIBRARY_SEARCH_APPLICATION_DIR|DONT_RESOLVE_DLL_REFERENCES);
        printf("image_unresolved=%lu ",unresolved?0:GetLastError());
        if(unresolved) FreeLibrary(unresolved);
        DWORD bytes=0;
        int spi_error=0;
        int spi=WSCEnumProtocols(nullptr,nullptr,&bytes,&spi_error);
        printf("catalog_enum=%d catalog_enum_error=%d catalog_bytes=%lu ",spi,spi_error,bytes);
        HANDLE output=CreateFileW(L"scratch",GENERIC_WRITE,0,nullptr,OPEN_EXISTING,0,nullptr);
        char payload[32]{};
        DWORD written=0;
        if(output!=INVALID_HANDLE_VALUE) {
            WriteFile(output,payload,sizeof(payload),&written,nullptr);
            CloseHandle(output);
        }
        printf("scratch=%lu ",written);
        for(auto dll:{L"version.dll",L"bcrypt.dll",L"vcruntime140.dll",L"ws2_32.dll",L"python312.dll"}) {
            HMODULE loaded=LoadLibraryExW(dll,nullptr,LOAD_LIBRARY_SEARCH_APPLICATION_DIR|LOAD_LIBRARY_SEARCH_SYSTEM32);
            auto errLoad=loaded?0:GetLastError();
            printf("%ls=%lu ",dll,errLoad);
            if(loaded) FreeLibrary(loaded);
        }
    }
    // Query access only. Never read registry values or change the catalog.
    for(auto key:{L"SYSTEM\\CurrentControlSet\\Services\\WinSock2\\Parameters",
                  L"SYSTEM\\CurrentControlSet\\Services\\WinSock2\\Parameters\\Protocol_Catalog9"}) {
        auto access=RegOpenKeyExW(HKEY_LOCAL_MACHINE,key,0,KEY_READ,&reg);
        printf("catalog%u=%ld ",(unsigned)wcslen(key),access);
        if(!access) RegCloseKey(reg);
        auto minimal=RegOpenKeyExW(HKEY_LOCAL_MACHINE,key,0,KEY_QUERY_VALUE,&reg);
        printf("query%u=%ld ",(unsigned)wcslen(key),minimal);
        if(!minimal) RegCloseKey(reg);
    }
    WSADATA data{};
    int ws=WSAStartup(MAKEWORD(2,2),&data);
    printf("winsock=%d ",ws);
    for(int i=0;i<4;i++) {
        int status=ws?-1:send_local(i<2?AF_INET:AF_INET6,i%2?SOCK_DGRAM:SOCK_STREAM,
                              (unsigned short)_wtoi(argv[i+3]));
        printf("net%d=%d ",i,status);
    }
    if(!ws) WSACleanup();
    printf("commit_before=%zu ",private_commit());
    void* small=VirtualAlloc(nullptr,32ull<<20,MEM_COMMIT|MEM_RESERVE,PAGE_READWRITE);
    require(small!=nullptr,"small commit");
    for(size_t offset=0;offset<(32ull<<20);offset+=4096)
        static_cast<volatile char*>(small)[offset]=1;
    printf("commit_held=%zu ",private_commit());
    void* p=VirtualAlloc(nullptr,128ull<<20,MEM_COMMIT|MEM_RESERVE,PAGE_READWRITE);
    printf("overcommit=%lu ",p?0:GetLastError());
    printf("commit_after_request=%zu ",private_commit());
    if(p) VirtualFree(p,0,MEM_RELEASE);
    VirtualFree(small,0,MEM_RELEASE);
    printf("commit_released=%zu ",private_commit());
    spawn(image(GetCurrentProcess()),"child",true);
    spawn(image(GetCurrentProcess()),"extra",true);
    puts("ready");
    fflush(stdout);
    Sleep(15000);
    return 0;
}

void verify(HANDLE process, PSID expected) {
    HANDLE token{};
    require(OpenProcessToken(process,TOKEN_QUERY,&token)!=0,"open token");
    DWORD lpac=0,app=0,n=0;
    alignas(void*) BYTE caps[4096]{}, sid[1024]{};
    require(GetTokenInformation(token,TokenIsAppContainer,&app,sizeof(app),&n)!=0,"app");
    if(expected) lpac=restricted(token);
    require(GetTokenInformation(token,TokenCapabilities,caps,sizeof(caps),&n)!=0,"caps");
    require(GetTokenInformation(token,TokenAppContainerSid,sid,sizeof(sid),&n)!=0,"sid");
    auto actual=((TOKEN_APPCONTAINER_INFORMATION*)sid)->TokenAppContainer;
    auto count=((TOKEN_GROUPS*)caps)->GroupCount;
    bool match=expected?(actual && EqualSid(expected,actual)):!actual;
    printf("app=%lu lpac=%lu caps=%lu sid_match=%d ",app,lpac,count,match);
    require(match && app==!!expected && lpac==!!expected && !count,"identity");
    CloseHandle(token);
}

int wmain(int argc, wchar_t** argv) {
    if(argc==2 && wstring(argv[1])==L"wait") {Sleep(15000); return 0;}
    if(argc==2 && wstring(argv[1])==L"exit") return 0;
    if(argc==7 && (wstring(argv[1])==L"diag" || wstring(argv[1])==L"load" || wstring(argv[1])==L"probe" || wstring(argv[1])==L"idle")) return probe(argv);
    if(argc!=8) return 1;
    setvbuf(stdout,nullptr,_IONBF,0);
    PSID sid{};
    if(wstring(argv[1])!=L"control")
        require(ConvertStringSidToSidW(argv[1],&sid)!=0,"sid parse");
    wstring mode=argv[7];
    bool single=mode==L"net" || mode==L"aggregate" || mode==L"load" ||
                mode==L"demand" || mode==L"python" || mode==L"math" || mode==L"single";
    if(mode==L"demand" && sid) return 2;
    HANDLE job=CreateJobObjectW(nullptr,nullptr);
    JOBOBJECT_EXTENDED_LIMIT_INFORMATION limits{};
    limits.BasicLimitInformation.LimitFlags=JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE|
        JOB_OBJECT_LIMIT_ACTIVE_PROCESS|JOB_OBJECT_LIMIT_JOB_MEMORY|JOB_OBJECT_LIMIT_PROCESS_MEMORY;
    limits.BasicLimitInformation.ActiveProcessLimit=single?1:2;
    if(mode==L"net") limits.BasicLimitInformation.LimitFlags &= ~JOB_OBJECT_LIMIT_JOB_MEMORY;
    if(mode==L"aggregate") limits.BasicLimitInformation.LimitFlags &= ~JOB_OBJECT_LIMIT_PROCESS_MEMORY;
    limits.JobMemoryLimit=limits.ProcessMemoryLimit=64ull<<20;
    require(SetInformationJobObject(job,JobObjectExtendedLimitInformation,&limits,sizeof(limits))!=0,"limits");
    JOBOBJECT_CPU_RATE_CONTROL_INFORMATION cpu{};
    cpu.ControlFlags=JOB_OBJECT_CPU_RATE_CONTROL_ENABLE|JOB_OBJECT_CPU_RATE_CONTROL_HARD_CAP;
    cpu.CpuRate=2500;
    if(mode!=L"demand") {
    require(SetInformationJobObject(job,JobObjectCpuRateControlInformation,&cpu,sizeof(cpu))!=0,"cpu cap");
    cpu={};
    require(QueryInformationJobObject(job,JobObjectCpuRateControlInformation,&cpu,sizeof(cpu),nullptr)
            && cpu.CpuRate==2500 && (cpu.ControlFlags&JOB_OBJECT_CPU_RATE_CONTROL_HARD_CAP),"cpu readback");
    printf("cpu_cap=%lu ",cpu.CpuRate);
    }
    SECURITY_ATTRIBUTES sa{sizeof(sa),nullptr,TRUE};
    HANDLE reader{},writer{};
    require(CreatePipe(&reader,&writer,&sa,4096)!=0,"pipe");
    require(SetHandleInformation(reader,HANDLE_FLAG_INHERIT,0)!=0,"pipe flags");
    STARTUPINFOEXW startup{};
    startup.StartupInfo.cb=sizeof(startup);
    startup.StartupInfo.dwFlags=STARTF_USESTDHANDLES;
    startup.StartupInfo.hStdOutput=writer;
    startup.StartupInfo.hStdError=writer;
    SIZE_T length=0;
    DWORD attrs=sid?4:2;
    InitializeProcThreadAttributeList(nullptr,attrs,0,&length);
    std::vector<BYTE> buf(length);
    auto list=startup.lpAttributeList=(LPPROC_THREAD_ATTRIBUTE_LIST)buf.data();
    require(InitializeProcThreadAttributeList(list,attrs,0,&length)!=0,"attrs");
    auto add=[&](DWORD id,void* data,SIZE_T size) {
        require(UpdateProcThreadAttribute(list,0,id,data,size,nullptr,nullptr)!=0,"attribute");
    };
    SECURITY_CAPABILITIES security{sid,nullptr,0,0};
    DWORD policy=PROCESS_CREATION_ALL_APPLICATION_PACKAGES_OPT_OUT;
    if(sid) {
        add(PROC_THREAD_ATTRIBUTE_SECURITY_CAPABILITIES,&security,sizeof(security));
        add(PROC_THREAD_ATTRIBUTE_ALL_APPLICATION_PACKAGES_POLICY,&policy,sizeof(policy));
    }
    add(PROC_THREAD_ATTRIBUTE_HANDLE_LIST,&writer,sizeof(writer));
    add(PROC_THREAD_ATTRIBUTE_JOB_LIST,&job,sizeof(job));
    HANDLE event=CreateEventW(nullptr,TRUE,FALSE,argv[2]);
    require(event && GetLastError()!=ERROR_ALREADY_EXISTS,"event");
    wstring exe=image(GetCurrentProcess()), cmd=L"\""+exe+L"\" probe";
    if(wstring(argv[7])==L"idle") cmd.replace(cmd.size()-5,5,L"idle");
    for(int i=2;i<7;i++) cmd+=L" "+wstring(argv[i]);
    if(mode==L"net" || mode==L"aggregate") cmd.replace(exe.size()+3,5,L"diag");
    if(mode==L"single") cmd=L"\""+exe+L"\" idle 0 0 0 0 0";
    if(mode==L"load" || mode==L"demand") cmd=L"\""+exe+L"\" load 0 0 0 0 0";
    if(mode==L"python" || mode==L"math") {
        exe=exe.substr(0,exe.find_last_of(L'\\')+1)+L"python.exe";
        cmd=L"\""+exe+L"\" -I -B -S sample.py "+mode;
    }
    PROCESS_INFORMATION pi{};
    LARGE_INTEGER start,end,freq;
    QueryPerformanceFrequency(&freq);
    QueryPerformanceCounter(&start);
    require(CreateProcessW(exe.c_str(),cmd.data(),nullptr,nullptr,TRUE,
            CREATE_SUSPENDED|EXTENDED_STARTUPINFO_PRESENT|DETACHED_PROCESS,
            nullptr,nullptr,&startup.StartupInfo,&pi)!=0,"launch");
    CloseHandle(writer);
    BOOL member=FALSE;
    require(IsProcessInJob(pi.hProcess,job,&member) && member &&
        image(pi.hProcess)==exe && GetProcessId(pi.hProcess)==pi.dwProcessId,"ownership");
    printf("owned=%lu ",pi.dwProcessId);
    verify(pi.hProcess,sid);
    require(ResumeThread(pi.hThread)==1,"resume");
    char frame[4097]{};
    DWORD used=0,n;
    while(used<4096 && ReadFile(reader,frame+used,4096-used,&n,nullptr) && n) {
        used+=n;
        if(strstr(frame,"ready\n") || strstr(frame,"ready\r\n")) break;
    }
    QueryPerformanceCounter(&end);
    printf("start=%lld frequency=%lld ",start.QuadPart,freq.QuadPart);
    printf("frame=%lu %s",used,frame);
    if(!used) {
        WaitForSingleObject(pi.hProcess,500);
        DWORD code;
        GetExitCodeProcess(pi.hProcess,&code);
        printf("exit=%lx\n",code);
    }
    require(used && used<4096 && strstr(frame,"ready"),"response");
    if(wstring(argv[7])==L"timeout")
        require(WaitForSingleObject(pi.hProcess,200)==WAIT_TIMEOUT,"timeout");
    JOBOBJECT_BASIC_ACCOUNTING_INFORMATION stats{};
    auto query=[&]() {
        require(QueryInformationJobObject(job,JobObjectBasicAccountingInformation,&stats,sizeof(stats),nullptr)!=0,"stats");
    };
    query();
    require(QueryInformationJobObject(job,JobObjectExtendedLimitInformation,&limits,sizeof(limits),nullptr)!=0,"peak");
    require((mode==L"net" || limits.JobMemoryLimit==(64ull<<20)) &&
            (mode==L"aggregate" || limits.ProcessMemoryLimit==(64ull<<20)) &&
            limits.BasicLimitInformation.ActiveProcessLimit==(single?1u:2u),
            "limit readback");
    printf("active=%lu elapsed_ms=%.3f cpu_ms=%.3f peak_bytes=%zu\n",stats.ActiveProcesses,
        1000.*(end.QuadPart-start.QuadPart)/freq.QuadPart,
        (stats.TotalKernelTime.QuadPart+stats.TotalUserTime.QuadPart)/10000.,limits.PeakJobMemoryUsed);
    // Job accounting may include a rejected child transiently. Record live IDs.
    alignas(void*) BYTE ids[1024]{};
    Sleep(40);
    require(QueryInformationJobObject(job,JobObjectBasicProcessIdList,ids,sizeof(ids),nullptr)!=0,"pids");
    auto listIds=(JOBOBJECT_BASIC_PROCESS_ID_LIST*)ids;
    for(DWORD i=0;i<listIds->NumberOfProcessIdsInList;i++)
        printf("live%lu=%zu ",i,listIds->ProcessIdList[i]);
    puts("");
    if(wstring(argv[7])==L"loss") ExitProcess(44);
    QueryPerformanceCounter(&start);
    require(TerminateJobObject(job,1)!=0,"terminate");
    for(int i=0;i<200 && stats.ActiveProcesses;i++) {Sleep(10);query();}
    QueryPerformanceCounter(&end);
    printf("stop_ms=%.3f ",1000.*(end.QuadPart-start.QuadPart)/freq.QuadPart);
    printf("remaining=%lu\n",stats.ActiveProcesses);
    require(!stats.ActiveProcesses,"cleanup");
    return 0;
}
