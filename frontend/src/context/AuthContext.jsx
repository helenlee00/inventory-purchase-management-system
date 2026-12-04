
import { createContext, useContext, useMemo, useState } from "react";

const AuthContext = createContext(null);

const USERS_KEY = "stockflow_users";
const SESSION_KEY = "stockflow_current_user";

// Demo accounts for frontend development only.
// Replace this mock authentication with the FastAPI API before deployment.
const demoUsers = [
  {
    id: 1,
    username: "admin",
    fullName: "System Administrator",
    email: "admin@stockflow.local",
    password: "admin123",
    role: "ADM",
    active: true,
  },
  {
    id: 2,
    username: "manager",
    fullName: "Warehouse Manager",
    email: "manager@stockflow.local",
    password: "manager123",
    role: "MGR",
    active: true,
  },
  {
    id: 3,
    username: "warehouse",
    fullName: "Warehouse Staff",
    email: "warehouse@stockflow.local",
    password: "warehouse123",
    role: "WH",
    active: true,
  },
];

// Read data from localStorage safely.
function readStorage(key, fallback) {
  try {
    const raw = localStorage.getItem(key);
    return raw ? JSON.parse(raw) : fallback;
  } catch (error) {
    console.error(`Cannot read ${key}:`, error);
    return fallback;
  }
}

// Save data to localStorage.
function saveStorage(key, value) {
  try {
    localStorage.setItem(key, JSON.stringify(value));
    return true;
  } catch (error) {
    console.error(`Cannot save ${key}:`, error);
    return false;
  }
}

// Initialize demo users on the first application run.
function getInitialUsers() {
  const storedUsers = readStorage(USERS_KEY, null);

  if (Array.isArray(storedUsers) && storedUsers.length > 0) {
    return storedUsers;
  }

  saveStorage(USERS_KEY, demoUsers);
  return demoUsers;
}

export function AuthProvider({ children }) {
  const [users, setUsers] = useState(getInitialUsers);

  const [currentUser, setCurrentUser] = useState(() =>
    readStorage(SESSION_KEY, null)
  );

  // Update users and persist them.
  const persistUsers = (updatedUsers) => {
    const saved = saveStorage(USERS_KEY, updatedUsers);

    if (!saved) {
      return false;
    }

    setUsers(updatedUsers);
    return true;
  };

  // LOGIN
  const login = (username, password) => {
    const normalizedUsername = username.trim().toLowerCase();

    const matchedUser = users.find(
      (user) =>
        user.username.toLowerCase() === normalizedUsername &&
        user.password === password
    );

    if (!matchedUser) {
      return {
        success: false,
        message: "Invalid username or password.",
      };
    }

    if (!matchedUser.active) {
      return {
        success: false,
        message:
          "This account is locked. Please contact the administrator.",
      };
    }

    const sessionUser = {
      id: matchedUser.id,
      username: matchedUser.username,
      fullName: matchedUser.fullName,
      email: matchedUser.email,
      role: matchedUser.role,
    };

    const saved = saveStorage(SESSION_KEY, sessionUser);

    if (!saved) {
      return {
        success: false,
        message: "Unable to save login session.",
      };
    }

    setCurrentUser(sessionUser);

    return { success: true };
  };

  // LOGOUT
  const logout = () => {
    localStorage.removeItem(SESSION_KEY);
    setCurrentUser(null);
  };

  // CREATE USER - ADM only through protected page.
  const createUser = (userData) => {
    const username = userData.username.trim();
    const email = userData.email.trim().toLowerCase();

    const usernameExists = users.some(
      (user) =>
        user.username.toLowerCase() === username.toLowerCase()
    );

    if (usernameExists) {
      return {
        success: false,
        message: "Username already exists.",
      };
    }

    const emailExists = users.some(
      (user) => user.email.toLowerCase() === email
    );

    if (emailExists) {
      return {
        success: false,
        message: "Email already exists.",
      };
    }

    const nextId =
      Math.max(0, ...users.map((user) => Number(user.id) || 0)) + 1;

    const newUser = {
      id: nextId,
      username,
      fullName: userData.fullName.trim(),
      email,
      password: userData.password,
      role: userData.role,
      active: true,
    };

    const saved = persistUsers([...users, newUser]);

    if (!saved) {
      return {
        success: false,
        message: "Unable to save the new user.",
      };
    }

    return { success: true };
  };

  // UPDATE USER
  const updateUser = (userId, changes) => {
    const targetUser = users.find((user) => user.id === userId);

    if (!targetUser) {
      return {
        success: false,
        message: "User not found.",
      };
    }

    const username = changes.username.trim();
    const email = changes.email.trim().toLowerCase();

    const usernameExists = users.some(
      (user) =>
        user.id !== userId &&
        user.username.toLowerCase() === username.toLowerCase()
    );

    if (usernameExists) {
      return {
        success: false,
        message: "Username already exists.",
      };
    }

    const emailExists = users.some(
      (user) =>
        user.id !== userId &&
        user.email.toLowerCase() === email
    );

    if (emailExists) {
      return {
        success: false,
        message: "Email already exists.",
      };
    }

    const updatedUsers = users.map((user) =>
      user.id === userId
        ? {
            ...user,
            username,
            fullName: changes.fullName.trim(),
            email,
            role: changes.role,
            ...(changes.password
              ? { password: changes.password }
              : {}),
          }
        : user
    );

    const saved = persistUsers(updatedUsers);

    if (!saved) {
      return {
        success: false,
        message: "Unable to update user.",
      };
    }

    // Update current session if the edited user is logged in.
    if (currentUser?.id === userId) {
      const updatedUser = updatedUsers.find(
        (user) => user.id === userId
      );

      const sessionUser = {
        id: updatedUser.id,
        username: updatedUser.username,
        fullName: updatedUser.fullName,
        email: updatedUser.email,
        role: updatedUser.role,
      };

      saveStorage(SESSION_KEY, sessionUser);
      setCurrentUser(sessionUser);
    }

    return { success: true };
  };

  // LOCK / UNLOCK USER
  const setUserActive = (userId, active) => {
    const targetUser = users.find((user) => user.id === userId);

    if (!targetUser) {
      return {
        success: false,
        message: "User not found.",
      };
    }

    // Prevent users from locking their own account.
    if (!active && currentUser?.id === userId) {
      return {
        success: false,
        message: "You cannot lock your own account.",
      };
    }

    // Always keep at least one active administrator.
    if (!active && targetUser.role === "ADM") {
      const activeAdmins = users.filter(
        (user) => user.role === "ADM" && user.active
      );

      if (activeAdmins.length <= 1) {
        return {
          success: false,
          message:
            "At least one active administrator account must remain.",
        };
      }
    }

    const updatedUsers = users.map((user) =>
      user.id === userId
        ? { ...user, active }
        : user
    );

    const saved = persistUsers(updatedUsers);

    if (!saved) {
      return {
        success: false,
        message: "Unable to update account status.",
      };
    }

    return { success: true };
  };

  // Shared authentication data and functions.
  const value = useMemo(
    () => ({
      users,
      currentUser,
      isAuthenticated: Boolean(currentUser),
      login,
      logout,
      createUser,
      updateUser,
      setUserActive,
    }),
    [users, currentUser]
  );

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  );
}

// Custom hook to access authentication context.
export function useAuth() {
  const context = useContext(AuthContext);

  if (!context) {
    throw new Error(
      "useAuth must be used inside AuthProvider."
    );
  }

  return context;
}
