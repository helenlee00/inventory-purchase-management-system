import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Loader2, Search } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { localResults, remoteResults } from "../../services/searchApi";

const MIN_LENGTH = 2;
const DELAY_MS = 250;

/** Navbar search: products, suppliers, users, document numbers and pages, by permission. */
export default function GlobalSearch() {
  const { currentUser } = useAuth();
  const permissions = useMemo(() => currentUser?.permissions || [], [currentUser]);
  const navigate = useNavigate();
  const inputRef = useRef(null);
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const [remote, setRemote] = useState({ term: "", groups: [] }); // results belong to `term`

  const term = query.trim();
  const searching = term.length >= MIN_LENGTH;

  // Ask the backend once typing pauses; drop the answer of an older term.
  useEffect(() => {
    if (term.length < MIN_LENGTH) return undefined;
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      remoteResults(term, permissions, controller.signal)
        .then((groups) => setRemote({ term, groups }))
        .catch(() => setRemote({ term, groups: [] }));
    }, DELAY_MS);
    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [term, permissions]);

  // Ctrl+K (Cmd+K on Mac) jumps to the search box from anywhere.
  useEffect(() => {
    const onKey = (event) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        inputRef.current?.focus();
        setOpen(true);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const loading = searching && remote.term !== term;
  const groups = searching ? [...localResults(term, permissions), ...(remote.term === term ? remote.groups : [])] : [];
  const items = groups.flatMap((group) => group.items);
  const current = Math.min(active, Math.max(items.length - 1, 0));

  const go = (item) => {
    navigate(item.path);
    setQuery("");
    setOpen(false);
    inputRef.current?.blur();
  };

  const onKeyDown = (event) => {
    if (event.key === "Escape") {
      setOpen(false);
      inputRef.current?.blur();
    } else if (event.key === "ArrowDown" && items.length) {
      event.preventDefault();
      setOpen(true);
      setActive((current + 1) % items.length);
    } else if (event.key === "ArrowUp" && items.length) {
      event.preventDefault();
      setActive((current - 1 + items.length) % items.length);
    } else if (event.key === "Enter" && items[current]) {
      event.preventDefault();
      go(items[current]);
    }
  };

  let index = -1; // position of each item in `items`, for the highlight
  return <div className="relative hidden sm:block">
    <div className="flex items-center gap-2 rounded-lg bg-slate-100 px-3 py-2 dark:bg-slate-800">
      {loading ? <Loader2 size={17} className="animate-spin text-slate-400" /> : <Search size={17} className="text-slate-400" />}
      <input
        ref={inputRef}
        type="search"
        value={query}
        onChange={(event) => { setQuery(event.target.value); setActive(0); setOpen(true); }}
        onFocus={() => setOpen(true)}
        onBlur={() => setOpen(false)}
        onKeyDown={onKeyDown}
        placeholder="Search products, codes…"
        aria-label="Search"
        aria-expanded={open && searching}
        aria-controls="global-search-results"
        role="combobox"
        aria-autocomplete="list"
        className="w-56 bg-transparent text-sm text-slate-700 outline-none placeholder:text-slate-400 dark:text-white"
      />
      <kbd className="hidden rounded border border-slate-300 px-1.5 text-[10px] font-medium text-slate-400 lg:inline dark:border-slate-600">Ctrl K</kbd>
    </div>

    {open && searching && <div id="global-search-results" role="listbox" className="absolute left-0 top-12 z-50 max-h-[70vh] w-96 overflow-y-auto rounded-xl border border-slate-200 bg-white py-2 shadow-xl dark:border-slate-700 dark:bg-slate-900">
      {groups.map((group) => <div key={group.title} className="py-1">
        <p className="px-4 py-1 text-[11px] font-semibold uppercase tracking-wide text-slate-400">{group.title}</p>
        {group.items.map((item) => {
          index += 1;
          const position = index;
          return <button
            key={item.key}
            type="button"
            role="option"
            aria-selected={position === current}
            // mousedown, not click: the input loses focus (and closes the list) before a click.
            onMouseDown={(event) => { event.preventDefault(); go(item); }}
            onMouseEnter={() => setActive(position)}
            className={`flex w-full flex-col px-4 py-2 text-left ${position === current ? "bg-emerald-50 dark:bg-emerald-900/30" : ""}`}
          >
            <span className="truncate text-sm font-medium text-slate-800 dark:text-white">{item.label}</span>
            <span className="truncate text-xs text-slate-500 dark:text-slate-400">{item.detail}</span>
          </button>;
        })}
      </div>)}
      {!items.length && <p className="px-4 py-3 text-sm text-slate-500 dark:text-slate-400">{loading ? "Searching…" : `No results for "${term}".`}</p>}
    </div>}
  </div>;
}