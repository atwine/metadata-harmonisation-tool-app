import { create } from "zustand";
import { createJSONStorage, persist } from "zustand/middleware";

interface WizardState {
  currentStudy: string | null;
  setCurrentStudy: (s: string | null) => void;
  relationalModeEnabled: boolean;
  toggleRelationalMode: () => void;
  operatorName: string;
  setOperatorName: (n: string) => void;
  // Off by default (issue #18) — AfPO population/ethnicity mapping is an
  // opt-in pathway, not something every study wants forced on it.
  afpoMappingEnabled: boolean;
  toggleAfpoMapping: () => void;
}

// The AfPO switch is saved in sessionStorage, like the AI settings: a reload
// used to switch it off silently, so Map Studies asked for it again and the
// testing build stopped requiring its AfPO check-in.
export const useWizardStore = create<WizardState>()(
  persist(
    (set) => ({
      currentStudy: null,
      setCurrentStudy: (s) => set({ currentStudy: s }),
      relationalModeEnabled: true,
      toggleRelationalMode: () =>
        set((st) => ({ relationalModeEnabled: !st.relationalModeEnabled })),
      operatorName: "",
      setOperatorName: (n) => set({ operatorName: n }),
      afpoMappingEnabled: false,
      toggleAfpoMapping: () => set((st) => ({ afpoMappingEnabled: !st.afpoMappingEnabled })),
    }),
    {
      name: "mht-wizard",
      storage: createJSONStorage(() => sessionStorage),
      partialize: (s) => ({ afpoMappingEnabled: s.afpoMappingEnabled }),
      // Restored by the Sidebar after the first render, so server and client HTML agree.
      skipHydration: true,
    },
  ),
);
