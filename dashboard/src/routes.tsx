import type { RouteObject } from "react-router";
import { Layout } from "./Layout";
import { ClaimPage } from "./pages/ClaimPage";
import { Instructions } from "./pages/Instructions";
import { Queue } from "./pages/Queue";

export const routes: RouteObject[] = [
  {
    element: <Layout />,
    children: [
      { path: "/", element: <Queue /> },
      { path: "/claims/:claimId", element: <ClaimPage /> },
      { path: "/instructions", element: <Instructions /> },
    ],
  },
];
