import React, { useEffect, useMemo, useState } from "react";
import {
  Avatar,
  Badge,
  Breadcrumb,
  Button,
  Dropdown,
  Input,
  Layout,
  List,
  Menu,
  Modal,
  Popover,
  Select,
  Space,
  Tag,
  Typography,
} from "antd";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  BarChart3,
  Bell,
  Bot,
  Brain,
  Building2,
  CalendarClock,
  CheckCheck,
  CreditCard,
  FolderKanban,
  Kanban,
  LayoutDashboard,
  Layers,
  LogOut,
  Megaphone,
  MessageSquare,
  Moon,
  PanelLeftClose,
  PanelLeftOpen,
  PhoneCall,
  Plug,
  Search,
  Settings,
  Sun,
  UserCheck,
  Users,
  Webhook,
  Workflow,
} from "lucide-react";
import { Link, Outlet, useLocation, useNavigate } from "react-router-dom";
import { apiClient } from "../../api/client";
import { useAuth } from "../../context/AuthContext";
import type { GlobalSearchResult, NotificationItem, PaginatedResponse } from "../../types";

const { Header, Sider, Content } = Layout;

const ROUTE_LABELS: Record<string, string> = {
  "": "Dashboard",
  workspaces: "Workspaces",
  leads: "Leads",
  pipeline: "Pipeline Kanban",
  followups: "Follow-ups",
  campaigns: "Campaigns",
  whatsapp: "WhatsApp Inbox",
  ai: "AI Sales Engine",
  voice: "AI Voice Calling",
  automation: "Automation Workflows",
  intelligence: "Sales Intelligence",
  billing: "Billing & White-Label",
  reports: "Reports & Analytics",
  integrations: "Integration Monitor",
  organizations: "Organizations",
  projects: "Projects",
  users: "Users & Roles",
  settings: "Settings & Audit",
  profile: "Profile & Security",
};

export const AppLayout: React.FC = () => {
  const [collapsed, setCollapsed] = useState(false);
  const [searchOpen, setSearchOpen] = useState(false);
  const [globalQuery, setGlobalQuery] = useState("");
  const [searchResults, setSearchResults] = useState<GlobalSearchResult[]>([]);

  const {
    user,
    organizations,
    projects,
    activeOrg,
    activeProject,
    selectOrganization,
    selectProject,
    logout,
    darkMode,
    toggleTheme,
    hasPermission,
  } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setSearchOpen((prev) => !prev);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  useEffect(() => {
    const q = globalQuery.trim();
    if (!searchOpen || q.length < 2) {
      setSearchResults([]);
      return;
    }
    const timer = setTimeout(async () => {
      try {
        const res = await apiClient.get<{ results: GlobalSearchResult[] }>("/search/", { params: { q } });
        setSearchResults(res.data.results || []);
      } catch {
        setSearchResults([]);
      }
    }, 180);
    return () => clearTimeout(timer);
  }, [globalQuery, searchOpen]);

  const orgProjects = useMemo(
    () => projects.filter((p) => p.organization_id === activeOrg?.id),
    [projects, activeOrg]
  );

  const { data: unreadData } = useQuery({
    queryKey: ["notifications-unread"],
    queryFn: async () => (await apiClient.get<{ unread_count: number }>("/notifications/unread-count/")).data,
    refetchInterval: 30000,
  });

  const { data: notifList } = useQuery({
    queryKey: ["notifications-list"],
    queryFn: async () =>
      (await apiClient.get<PaginatedResponse<NotificationItem>>("/notifications/?page_size=8")).data.results,
  });

  const handleMarkRead = async (id: string) => {
    await apiClient.post(`/notifications/${id}/read/`);
    queryClient.invalidateQueries({ queryKey: ["notifications-unread"] });
    queryClient.invalidateQueries({ queryKey: ["notifications-list"] });
  };

  const handleMarkAllRead = async () => {
    await apiClient.post("/notifications/read-all/");
    queryClient.invalidateQueries({ queryKey: ["notifications-unread"] });
    queryClient.invalidateQueries({ queryKey: ["notifications-list"] });
  };

  const selectedKey = useMemo(() => {
    const seg = location.pathname.split("/").filter(Boolean)[0] || "";
    return `/${seg}`;
  }, [location.pathname]);

  const breadcrumbItems = useMemo(() => {
    const parts = location.pathname.split("/").filter(Boolean);
    const items = [{ title: <Link to="/">Home</Link> }];
    if (parts.length === 0) {
      items.push({ title: <span>Dashboard</span> });
    } else {
      parts.forEach((p, idx) => {
        const label = ROUTE_LABELS[p] || (idx > 0 ? "Detail" : p);
        const path = "/" + parts.slice(0, idx + 1).join("/");
        items.push({
          title: idx === parts.length - 1 ? <span>{label}</span> : <Link to={path}>{label}</Link>,
        });
      });
    }
    return items;
  }, [location.pathname]);

  const menuItems = useMemo(() => {
    const items = [
      { key: "/", icon: <LayoutDashboard size={17} />, label: "Dashboard" },
      { key: "/intelligence", icon: <Brain size={17} />, label: "Sales Intelligence" },
      { key: "/workspaces", icon: <Layers size={17} />, label: "Workspaces" },
      { key: "/leads", icon: <Users size={17} />, label: "Leads" },
      { key: "/pipeline", icon: <Kanban size={17} />, label: "Kanban Pipeline" },
      { key: "/followups", icon: <CalendarClock size={17} />, label: "Follow-ups" },
      { key: "/campaigns", icon: <Megaphone size={17} />, label: "Campaigns" },
      { key: "/whatsapp", icon: <MessageSquare size={17} />, label: "WhatsApp Inbox" },
      { key: "/ai", icon: <Bot size={17} />, label: "AI Sales Engine" },
      { key: "/voice", icon: <PhoneCall size={17} />, label: "AI Voice Calling" },
      { key: "/automation", icon: <Workflow size={17} />, label: "Visual Workflows" },
      { key: "/reports", icon: <BarChart3 size={17} />, label: "Reports" },
    ];
    if (hasPermission("integration.view") || hasPermission("integration.manage")) {
      items.push({ key: "/integrations", icon: <Webhook size={17} />, label: "Integrations" });
    }
    if (hasPermission("org.view") || user?.is_platform_admin) {
      items.push({ key: "/organizations", icon: <Building2 size={17} />, label: "Organizations" });
    }
    items.push({ key: "/projects", icon: <FolderKanban size={17} />, label: "Projects" });
    if (hasPermission("user.view") || hasPermission("user.manage") || user?.is_platform_admin) {
      items.push({ key: "/users", icon: <UserCheck size={17} />, label: "Users & Roles" });
    }
    if (hasPermission("billing.view") || user?.is_platform_admin) {
      items.push({ key: "/billing", icon: <CreditCard size={17} />, label: "Billing & Plan" });
    }
    items.push({ key: "/settings", icon: <Settings size={17} />, label: "Settings" });
    return items;
  }, [hasPermission, user]);

  const brandName = activeOrg?.white_label?.brand_name || "Bizentrix SalesOS";
  const brandLogo = activeOrg?.white_label?.logo_url || activeOrg?.logo_url;

  const notifContent = (
    <div className="w-80">
      <div className="flex items-center justify-between pb-2 mb-2 border-b border-slate-200">
        <Typography.Text strong>Notifications</Typography.Text>
        <Button type="link" size="small" icon={<CheckCheck size={14} />} onClick={handleMarkAllRead}>
          Mark all read
        </Button>
      </div>
      <div className="max-h-72 overflow-y-auto space-y-2">
        {!notifList || notifList.length === 0 ? (
          <Typography.Text type="secondary" className="block py-4 text-center text-xs">
            No notifications yet
          </Typography.Text>
        ) : (
          notifList.map((n) => (
            <div
              key={n.id}
              onClick={() => !n.is_read && handleMarkRead(n.id)}
              className={`p-2 rounded-md cursor-pointer transition-colors ${
                n.is_read ? "opacity-70" : "bg-blue-50 dark:bg-slate-800"
              }`}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-semibold">{n.title}</span>
                {!n.is_read && <span className="w-2 h-2 rounded-full bg-blue-600 shrink-0" />}
              </div>
              <p className="text-xs text-slate-500 m-0 mt-0.5">{n.message}</p>
            </div>
          ))
        )}
      </div>
    </div>
  );

  return (
    <Layout className="min-h-screen">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:px-3 focus:py-1.5 focus:bg-blue-600 focus:text-white focus:rounded"
      >
        Skip to main content
      </a>

      <Sider
        collapsible
        collapsed={collapsed}
        onCollapse={setCollapsed}
        breakpoint="lg"
        collapsedWidth={72}
        trigger={null}
        width={240}
        theme={darkMode ? "dark" : "light"}
        className="border-r border-slate-200 dark:border-slate-800 shadow-sm"
      >
        <div className="h-16 flex items-center gap-2.5 px-4 border-b border-slate-200 dark:border-slate-800">
          {brandLogo ? (
            <img src={brandLogo} alt={brandName} className="w-8 h-8 rounded-lg object-cover shrink-0" />
          ) : (
            <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-blue-600 to-indigo-600 flex items-center justify-center text-white font-bold text-sm shrink-0">
              BX
            </div>
          )}
          {!collapsed && (
            <div className="overflow-hidden">
              <div className="font-bold text-sm leading-tight truncate">{brandName}</div>
              <div className="text-[11px] text-slate-500 truncate">
                {activeOrg?.white_label?.hide_powered_by ? activeOrg.name : "Enterprise AI SalesOS"}
              </div>
            </div>
          )}
        </div>
        <Menu
          mode="inline"
          theme={darkMode ? "dark" : "light"}
          selectedKeys={[selectedKey]}
          items={menuItems}
          onClick={({ key }) => navigate(key)}
          className="border-r-0 pt-2"
        />
      </Sider>

      <Layout>
        <Header
          className={`px-4 min-h-16 h-auto py-2 flex items-center justify-between gap-2 border-b border-slate-200 dark:border-slate-800 ${
            darkMode ? "bg-slate-900 text-slate-100" : "bg-white text-slate-900"
          }`}
        >
          <div className="flex items-center gap-2.5 flex-wrap">
            <Button
              type="text"
              icon={collapsed ? <PanelLeftOpen size={18} /> : <PanelLeftClose size={18} />}
              onClick={() => setCollapsed(!collapsed)}
              aria-label="Toggle sidebar"
            />
            <div className="flex items-center gap-2">
              <Tag color="blue" className="m-0 font-medium hidden sm:inline-flex items-center gap-1">
                <Building2 size={12} /> Org
              </Tag>
              <Select
                size="middle"
                style={{ minWidth: 170 }}
                value={activeOrg?.id}
                onChange={selectOrganization}
                placeholder="Select Organization"
                aria-label="Active Organization"
                options={organizations.map((o) => ({ label: `${o.name} (${o.code})`, value: o.id }))}
              />
            </div>
            <div className="flex items-center gap-2">
              <Tag color="purple" className="m-0 font-medium hidden sm:inline-flex items-center gap-1">
                <Plug size={12} /> Project
              </Tag>
              <Select
                size="middle"
                style={{ minWidth: 190 }}
                value={activeProject?.id}
                onChange={selectProject}
                placeholder="Select Project"
                aria-label="Active Project"
                options={orgProjects.map((p) => ({ label: `${p.name} (${p.code})`, value: p.id }))}
              />
            </div>
          </div>

          <Space size="small">
            <Button
              icon={<Search size={15} />}
              onClick={() => setSearchOpen(true)}
              aria-label="Global Command Search"
              className="hidden sm:inline-flex"
            >
              Search <kbd className="ml-1 text-[10px] text-slate-400">Ctrl+K</kbd>
            </Button>
            <Button
              type="text"
              icon={darkMode ? <Sun size={18} /> : <Moon size={18} />}
              onClick={toggleTheme}
              aria-label="Toggle theme"
            />
            <Popover content={notifContent} trigger="click" placement="bottomRight">
              <Badge count={unreadData?.unread_count || 0} size="small">
                <Button type="text" icon={<Bell size={18} />} aria-label="Notifications" />
              </Badge>
            </Popover>
            <Dropdown
              menu={{
                items: [
                  {
                    key: "profile",
                    label: "Profile, MFA & Security",
                    onClick: () => navigate("/profile"),
                  },
                  { type: "divider" },
                  {
                    key: "logout",
                    danger: true,
                    icon: <LogOut size={14} />,
                    label: "Logout",
                    onClick: async () => {
                      await logout();
                      navigate("/login");
                    },
                  },
                ],
              }}
            >
              <div
                className="flex items-center gap-2 cursor-pointer px-2 py-1 rounded-md hover:bg-slate-100 dark:hover:bg-slate-800"
                aria-label="User menu"
              >
                <Avatar size="small" className="bg-blue-600">
                  {user?.full_name?.charAt(0).toUpperCase() || "U"}
                </Avatar>
                <div className="hidden md:block leading-tight">
                  <div className="text-xs font-semibold">{user?.full_name}</div>
                  <div className="text-[11px] text-slate-500">
                    {activeProject?.role_code || activeOrg?.role_code || (user?.is_platform_admin ? "Super Admin" : "User")}
                  </div>
                </div>
              </div>
            </Dropdown>
          </Space>
        </Header>

        <Content id="main-content" tabIndex={-1} className="p-4 md:p-6 outline-none">
          <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
            <Breadcrumb items={breadcrumbItems} />
            {activeOrg && activeProject && (
              <div className="text-xs text-slate-500 flex items-center gap-1.5">
                <span>Active Workspace:</span>
                <strong className="text-slate-700 dark:text-slate-200">{activeOrg.name}</strong>
                <span>/</span>
                <strong className="text-blue-600">{activeProject.name}</strong>
              </div>
            )}
          </div>
          <Outlet />
        </Content>
      </Layout>

      <Modal
        title="Global Search (Ctrl+K)"
        open={searchOpen}
        onCancel={() => setSearchOpen(false)}
        footer={null}
      >
        <div className="space-y-3">
          <Input
            autoFocus
            size="large"
            prefix={<Search size={16} className="text-slate-400" />}
            placeholder="Search leads, phones, emails, projects, campaigns, WhatsApp..."
            value={globalQuery}
            onChange={(e) => setGlobalQuery(e.target.value)}
          />
          <List
            size="small"
            dataSource={searchResults}
            locale={{ emptyText: globalQuery.length < 2 ? "Type at least 2 characters to search" : "No matching records" }}
            renderItem={(item) => (
              <List.Item
                className="cursor-pointer hover:bg-slate-50 rounded px-2"
                onClick={() => {
                  setSearchOpen(false);
                  setGlobalQuery("");
                  navigate(item.route);
                }}
              >
                <List.Item.Meta
                  title={
                    <div className="flex items-center gap-2">
                      <Tag color="blue">{item.type.toUpperCase()}</Tag>
                      <span className="font-medium">{item.title}</span>
                    </div>
                  }
                  description={item.subtitle}
                />
              </List.Item>
            )}
          />
        </div>
      </Modal>
    </Layout>
  );
};
