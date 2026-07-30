import { Outlet } from "react-router-dom";
import { StudioShell } from "./StudioShell";

export function StudioLayout() {
  return (
    <StudioShell>
      <Outlet />
    </StudioShell>
  );
}
