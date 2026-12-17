export const sections = [
  { id: "runs", label: "Run explorer", icon: "telescope" },
  {
    id: "experiments",
    label: "Experiments",
    icon: "layers",
    alias: "Experiment library",
  },
  { id: "datasets", label: "Datasets", icon: "data", alias: "Dataset library" },
  { id: "models", label: "Model Registry", icon: "layers" },
  { id: "compare", label: "Compare runs", icon: "compare" },
  { id: "studio", label: "Training Studio", icon: "flask" },
  { id: "lab", label: "LLM Laboratory", icon: "flask" },
  { id: "help", label: "Help center", icon: "book" },
  {
    id: "qa",
    label: "Workspace Intelligence",
    icon: "intelligence",
    alias: "Q&A evidence search",
  },
] as const;
