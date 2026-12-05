import { NavLink, Outlet } from "react-router";

export function Layout() {
  return (
    <>
      <header>
        <strong>UnderCover</strong>
        <nav>
          <NavLink to="/" end>
            Queue
          </NavLink>
          <NavLink to="/instructions">Instructions</NavLink>
        </nav>
        <em>Claims platform</em>
      </header>
      <main>
        <Outlet />
      </main>
    </>
  );
}
