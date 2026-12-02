
import {
  Menu,
  Search,
  Bell,
  Sun,
  Moon,
  ChevronDown,
} from "lucide-react";

function Navbar({ onToggleSidebar, darkMode, onToggleTheme }) {
  return (
    <header className="sticky top-0 z-30 flex h-[72px] items-center
      justify-between border-b border-slate-200 bg-white px-6
      dark:border-slate-800 dark:bg-slate-900">

      <div className="flex items-center gap-4">
        <button
          onClick={onToggleSidebar}
          className="rounded-lg p-2 text-slate-500 hover:bg-slate-100
            dark:text-slate-300 dark:hover:bg-slate-800"
          title="Toggle sidebar"
        >
          <Menu size={21} />
        </button>

        <div className="hidden items-center gap-2 rounded-lg bg-slate-100
          px-3 py-2 sm:flex dark:bg-slate-800">
          <Search size={17} className="text-slate-400" />
          <input
            type="text"
            placeholder="Search..."
            className="w-48 bg-transparent text-sm outline-none
              text-slate-700 placeholder:text-slate-400
              dark:text-white"
          />
        </div>
      </div>

      <div className="flex items-center gap-3">
        <button
          onClick={onToggleTheme}
          title="Toggle theme"
          className="rounded-lg p-2 text-slate-500 hover:bg-slate-100
            dark:text-slate-300 dark:hover:bg-slate-800"
        >
          {darkMode ? <Sun size={20} /> : <Moon size={20} />}
        </button>

        <button
          className="relative rounded-lg p-2 text-slate-500
            hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
          title="Notifications"
        >
          <Bell size={20} />
          <span className="absolute right-2 top-2 h-2 w-2 rounded-full
            bg-red-500 ring-2 ring-white dark:ring-slate-900" />
        </button>

        <div className="ml-2 flex items-center gap-2 border-l
          border-slate-200 pl-4 dark:border-slate-700">
          <div className="flex h-9 w-9 items-center justify-center
            rounded-full bg-green-100 text-sm font-bold text-green-800
            dark:bg-green-900 dark:text-green-300">
            AD
          </div>

          <div className="hidden sm:block">
            <p className="text-sm font-semibold text-slate-800 dark:text-white">
              Admin
            </p>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Administrator
            </p>
          </div>

          <ChevronDown size={16} className="hidden text-slate-400 sm:block" />
        </div>
      </div>
    </header>
  );
}

export default Navbar;
