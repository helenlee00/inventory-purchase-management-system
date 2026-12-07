import { useState } from "react";
import { useLocation } from "react-router-dom";

/**
 * The search box state of a list page, filled from `?q=` in the URL.
 * The global search in the navbar opens pages as `/inventory?q=ELC-001`. Every
 * navigation has a new location key, so a new search from the navbar replaces
 * what was typed, even when the page is already open.
 */
export default function useUrlSearch() {
  const location = useLocation();
  const fromUrl = () => new URLSearchParams(location.search).get("q") || "";
  const [search, setSearch] = useState(fromUrl);
  const [seenKey, setSeenKey] = useState(location.key);
  if (location.key !== seenKey) {
    // Adjusting state while rendering (React docs: "storing information from previous renders").
    setSeenKey(location.key);
    setSearch(fromUrl());
  }
  return [search, setSearch];
}