import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { ACCESS_TOKEN_KEY, REFRESH_TOKEN_KEY, apiClient } from "../api/client";
import type { User, WorkspaceOrg, WorkspaceProject } from "../types";

const ACTIVE_ORG_KEY = "bizentrix_active_org_id";
const ACTIVE_PROJ_KEY = "bizentrix_active_project_id";
const THEME_KEY = "bizentrix_theme_mode";

interface AuthContextValue {
  user: User | null;
  organizations: WorkspaceOrg[];
  projects: WorkspaceProject[];
  activeOrg: WorkspaceOrg | null;
  activeProject: WorkspaceProject | null;
  isLoading: boolean;
  isAuthenticated: boolean;
  darkMode: boolean;
  toggleTheme: () => void;
  login: (email: string, password: string, otpCode?: string) => Promise<{ mfaRequired?: boolean; mfaToken?: string }>;
  verifyMfaLogin: (mfaToken: string, otpCode: string) => Promise<void>;
  logout: () => Promise<void>;
  refreshWorkspace: () => Promise<void>;
  selectOrganization: (orgId: string) => void;
  selectProject: (projectId: string) => void;
  hasPermission: (permCode: string) => boolean;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [organizations, setOrganizations] = useState<WorkspaceOrg[]>([]);
  const [projects, setProjects] = useState<WorkspaceProject[]>([]);
  const [activeOrgId, setActiveOrgId] = useState<string | null>(() => localStorage.getItem(ACTIVE_ORG_KEY));
  const [activeProjectId, setActiveProjectId] = useState<string | null>(() => localStorage.getItem(ACTIVE_PROJ_KEY));
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [darkMode, setDarkMode] = useState<boolean>(() => localStorage.getItem(THEME_KEY) === "dark");

  useEffect(() => {
    document.documentElement.classList.toggle("dark", darkMode);
    localStorage.setItem(THEME_KEY, darkMode ? "dark" : "light");
  }, [darkMode]);

  const toggleTheme = useCallback(() => setDarkMode((prev) => !prev), []);

  const refreshWorkspace = useCallback(async () => {
    const token = localStorage.getItem(ACCESS_TOKEN_KEY);
    if (!token) {
      setUser(null);
      setOrganizations([]);
      setProjects([]);
      setIsLoading(false);
      return;
    }
    try {
      const res = await apiClient.get<{
        user: User;
        organizations: WorkspaceOrg[];
        projects: WorkspaceProject[];
      }>("/auth/profile/");
      setUser(res.data.user);
      setOrganizations(res.data.organizations);
      setProjects(res.data.projects);

      // Reconcile active org & project
      const savedOrgId = localStorage.getItem(ACTIVE_ORG_KEY);
      const validOrg =
        res.data.organizations.find((o) => o.id === savedOrgId) || res.data.organizations[0] || null;
      if (validOrg) {
        setActiveOrgId(validOrg.id);
        localStorage.setItem(ACTIVE_ORG_KEY, validOrg.id);

        const orgProjects = res.data.projects.filter((p) => p.organization_id === validOrg.id);
        const savedProjId = localStorage.getItem(ACTIVE_PROJ_KEY);
        const validProj = orgProjects.find((p) => p.id === savedProjId) || orgProjects[0] || null;
        if (validProj) {
          setActiveProjectId(validProj.id);
          localStorage.setItem(ACTIVE_PROJ_KEY, validProj.id);
        } else {
          setActiveProjectId(null);
          localStorage.removeItem(ACTIVE_PROJ_KEY);
        }
      }
    } catch {
      setUser(null);
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshWorkspace();
    const onExpired = () => {
      setUser(null);
      setOrganizations([]);
      setProjects([]);
    };
    window.addEventListener("auth:session-expired", onExpired);
    return () => window.removeEventListener("auth:session-expired", onExpired);
  }, [refreshWorkspace]);

  const login = useCallback(
    async (email: string, password: string, otpCode?: string) => {
      const res = await apiClient.post("/auth/login/", {
        email,
        password,
        ...(otpCode ? { otp_code: otpCode } : {}),
      });
      if (res.data?.mfa_required) {
        return { mfaRequired: true, mfaToken: res.data.mfa_token as string };
      }
      localStorage.setItem(ACCESS_TOKEN_KEY, res.data.access);
      localStorage.setItem(REFRESH_TOKEN_KEY, res.data.refresh);
      await refreshWorkspace();
      return { mfaRequired: false };
    },
    [refreshWorkspace]
  );

  const verifyMfaLogin = useCallback(
    async (mfaToken: string, otpCode: string) => {
      const res = await apiClient.post("/auth/mfa/verify/", {
        mfa_token: mfaToken,
        otp_code: otpCode,
      });
      localStorage.setItem(ACCESS_TOKEN_KEY, res.data.access);
      localStorage.setItem(REFRESH_TOKEN_KEY, res.data.refresh);
      await refreshWorkspace();
    },
    [refreshWorkspace]
  );

  const logout = useCallback(async () => {
    const refresh = localStorage.getItem(REFRESH_TOKEN_KEY);
    try {
      if (refresh) {
        await apiClient.post("/auth/logout/", { refresh });
      }
    } catch {
      // Ignore logout network failures when clearing local tokens
    } finally {
      localStorage.removeItem(ACCESS_TOKEN_KEY);
      localStorage.removeItem(REFRESH_TOKEN_KEY);
      setUser(null);
      setOrganizations([]);
      setProjects([]);
    }
  }, []);

  const selectOrganization = useCallback(
    (orgId: string) => {
      setActiveOrgId(orgId);
      localStorage.setItem(ACTIVE_ORG_KEY, orgId);
      const firstProj = projects.find((p) => p.organization_id === orgId) || null;
      if (firstProj) {
        setActiveProjectId(firstProj.id);
        localStorage.setItem(ACTIVE_PROJ_KEY, firstProj.id);
      } else {
        setActiveProjectId(null);
        localStorage.removeItem(ACTIVE_PROJ_KEY);
      }
    },
    [projects]
  );

  const selectProject = useCallback(
    (projectId: string) => {
      const proj = projects.find((p) => p.id === projectId);
      if (proj) {
        setActiveOrgId(proj.organization_id);
        localStorage.setItem(ACTIVE_ORG_KEY, proj.organization_id);
        setActiveProjectId(proj.id);
        localStorage.setItem(ACTIVE_PROJ_KEY, proj.id);
        apiClient.post(`/projects/${proj.id}/access/`).catch(() => {});
      }
    },
    [projects]
  );

  const activeOrg = useMemo(
    () => organizations.find((o) => o.id === activeOrgId) || organizations[0] || null,
    [organizations, activeOrgId]
  );

  const activeProject = useMemo(() => {
    const orgProjects = projects.filter((p) => p.organization_id === activeOrg?.id);
    return orgProjects.find((p) => p.id === activeProjectId) || orgProjects[0] || null;
  }, [projects, activeOrg, activeProjectId]);

  const hasPermission = useCallback(
    (permCode: string) => {
      if (!user) return false;
      if (user.is_platform_admin) return true;
      if (activeOrg?.role_code === "organization_admin") return true;
      if (activeProject) {
        return activeProject.permissions.includes(permCode);
      }
      return false;
    },
    [user, activeOrg, activeProject]
  );

  return (
    <AuthContext.Provider
      value={{
        user,
        organizations,
        projects,
        activeOrg,
        activeProject,
        isLoading,
        isAuthenticated: Boolean(user),
        darkMode,
        toggleTheme,
        login,
        verifyMfaLogin,
        logout,
        refreshWorkspace,
        selectOrganization,
        selectProject,
        hasPermission,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
