import { createContext, useContext } from "react";

// Holds the function that opens the confirmation dialog. Provided once, in ConfirmProvider.
export const ConfirmContext = createContext(null);

/**
 * Returns `confirm(options) => Promise<boolean>`.
 * Use it where window.confirm used to be: `if (!(await confirm({...}))) return;`
 */
export function useConfirm() {
  const confirm = useContext(ConfirmContext);
  if (!confirm) {
    throw new Error("useConfirm must be used inside ConfirmProvider");
  }
  return confirm;
}
