import { type RouteConfig, index, route } from "@react-router/dev/routes";

export default [
  index("routes/home.tsx"),
  route("conversation/:id", "routes/conversation.$id.tsx"),
] satisfies RouteConfig;
