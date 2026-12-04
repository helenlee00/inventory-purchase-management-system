import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";
import api, { getApiErrorMessage, TOKEN_KEY } from "../services/api";

const AuthContext = createContext(null);

function normalizeUser(user) {
  return {
    ...user,
    fullName: user.full_name,
    mustChangePassword: user.must_change_password,
    active: user.status ? user.status === "ACTIVE" : undefined,
  };
}

function clearSession() {
  localStorage.removeItem(TOKEN_KEY);
}

export function AuthProvider({ children }) {
  const [currentUser, setCurrentUser] = useState(null);
  const [authLoading, setAuthLoading] = useState(true);

  const refreshCurrentUser = useCallback(async () => {
    const response = await api.get("/auth/me");
    const user = normalizeUser(response.data);
    setCurrentUser(user);
    return user;
  }, []);

  useEffect(() => {
    let active = true;

    const restoreSession = async () => {
      if (!localStorage.getItem(TOKEN_KEY)) {
        if (active) setAuthLoading(false);
        return;
      }

      try {
        const response = await api.get("/auth/me");
        if (active) setCurrentUser(normalizeUser(response.data));
      } catch {
        clearSession();
        if (active) setCurrentUser(null);
      } finally {
        if (active) setAuthLoading(false);
      }
    };

    const handleUnauthorized = () => {
      clearSession();
      setCurrentUser(null);
    };

    window.addEventListener("auth:unauthorized", handleUnauthorized);
    restoreSession();

    return () => {
      active = false;
      window.removeEventListener("auth:unauthorized", handleUnauthorized);
    };
  }, []);

  const login = useCallback(async (username, password) => {
    try {
      const response = await api.post("/auth/login", {
        username: username.trim(),
        password,
      });

      localStorage.setItem(TOKEN_KEY, response.data.access_token);
      setCurrentUser(normalizeUser(response.data.user));

      return { success: true, user: normalizeUser(response.data.user) };
    } catch (error) {
      return {
        success: false,
        message: getApiErrorMessage(error, "Unable to sign in."),
      };
    }
  }, []);

  const logout = useCallback(() => {
    clearSession();
    setCurrentUser(null);
  }, []);

  const changePassword = useCallback(async (currentPassword, newPassword) => {
    try {
      await api.post("/auth/change-password", {
        current_password: currentPassword,
        new_password: newPassword,
      });
      await refreshCurrentUser();
      return { success: true };
    } catch (error) {
      return {
        success: false,
        message: getApiErrorMessage(error, "Unable to change password."),
      };
    }
  }, [refreshCurrentUser]);

  const loadUsers = useCallback(async (params = {}) => {
    try {
      const response = await api.get("/users", {
        params: { page: 1, limit: 100, sort_by: "created_at", sort_order: "desc", ...params },
      });

      return {
        success: true,
        users: response.data.items.map(normalizeUser),
        total: response.data.total,
      };
    } catch (error) {
      return {
        success: false,
        message: getApiErrorMessage(error, "Unable to load user accounts."),
      };
    }
  }, []);

  const createUser = useCallback(async (userData) => {
    try {
      const response = await api.post("/users", {
        username: userData.username.trim().toLowerCase(),
        full_name: userData.fullName.trim(),
        email: userData.email?.trim() || null,
        role: userData.role,
        temporary_password: userData.temporaryPassword,
      });
      return { success: true, user: normalizeUser(response.data) };
    } catch (error) {
      return {
        success: false,
        message: getApiErrorMessage(error, "Unable to create user."),
        details: error.response?.data?.error?.details,
      };
    }
  }, []);

  const updateUser = useCallback(async (userId, changes) => {
    const payload = {};

    if (changes.fullName !== undefined) payload.full_name = changes.fullName.trim();
    if (changes.email !== undefined) payload.email = changes.email?.trim() || null;
    if (changes.role !== undefined) payload.role = changes.role;
    if (changes.status !== undefined) payload.status = changes.status;

    try {
      const response = await api.patch(`/users/${userId}`, payload);
      return { success: true, user: normalizeUser(response.data) };
    } catch (error) {
      return {
        success: false,
        message: getApiErrorMessage(error, "Unable to update user."),
        details: error.response?.data?.error?.details,
      };
    }
  }, []);

  const resetUserPassword = useCallback(async (userId, temporaryPassword) => {
    try {
      await api.post(`/users/${userId}/reset-password`, {
        temporary_password: temporaryPassword,
      });
      return { success: true };
    } catch (error) {
      return {
        success: false,
        message: getApiErrorMessage(error, "Unable to reset password."),
        details: error.response?.data?.error?.details,
      };
    }
  }, []);

  const value = useMemo(
    () => ({
      currentUser,
      authLoading,
      isAuthenticated: Boolean(currentUser),
      login,
      logout,
      refreshCurrentUser,
      changePassword,
      loadUsers,
      createUser,
      updateUser,
      resetUserPassword,
    }),
    [
      currentUser,
      authLoading,
      login,
      logout,
      refreshCurrentUser,
      changePassword,
      loadUsers,
      createUser,
      updateUser,
      resetUserPassword,
    ]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);

  if (!context) {
    throw new Error("useAuth must be used inside AuthProvider.");
  }

  return context;
}
