import { useEffect, useState } from "react";

function readPreference(key: string) {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}
function remember(key: string, value: string) {
  try {
    localStorage.setItem(key, value);
  } catch {
    /* The preference still applies for this visit. */
  }
}
const media = window.matchMedia("(prefers-color-scheme: dark)");
function preferredTheme() {
  const saved = readPreference("mlw.theme");
  return saved === "dark" || saved === "light"
    ? saved
    : media.matches
      ? "dark"
      : "light";
}
export function useShellPreferences() {
  const [theme, setTheme] = useState(preferredTheme);
  const [collapsed, setCollapsed] = useState(
    () => readPreference("mlw.sidebar") === "collapsed",
  );
  useEffect(() => {
    const sync = () => setTheme(preferredTheme());
    media.addEventListener("change", sync);
    return () => media.removeEventListener("change", sync);
  }, []);
  useEffect(() => {
    document.documentElement.dataset.theme = theme;
  }, [theme]);
  return {
    theme,
    collapsed,
    toggleTheme() {
      const next = theme === "dark" ? "light" : "dark";
      remember("mlw.theme", next);
      setTheme(next);
    },
    toggleSidebar() {
      remember("mlw.sidebar", collapsed ? "expanded" : "collapsed");
      setCollapsed(!collapsed);
    },
  };
}
