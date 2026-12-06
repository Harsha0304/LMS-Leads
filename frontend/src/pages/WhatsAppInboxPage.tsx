import React, { useMemo, useState } from "react";
import {
  Alert,
  Avatar,
  Badge,
  Button,
  Card,
  Divider,
  Empty,
  Input,
  Modal,
  Select,
  Space,
  Tag,
  Typography,
  message,
} from "antd";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertCircle,
  Bot,
  Check,
  CheckCheck,
  FileText,
  Hand,
  MessageSquare,
  Search,
  Send,
  Sparkles,
  UserCheck,
} from "lucide-react";
import dayjs from "dayjs";
import { Link } from "react-router-dom";
import { apiClient, getApiErrorMessage } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type {
  PaginatedResponse,
  WhatsAppConversation,
  WhatsAppMessage,
  WhatsAppTemplate,
} from "../types";

export const WhatsAppInboxPage: React.FC = () => {
  const { activeProject, hasPermission } = useAuth();
  const queryClient = useQueryClient();

  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<string | undefined>();
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [messageText, setMessageText] = useState("");
  const [noteText, setNoteText] = useState("");
  const [templateModalOpen, setTemplateModalOpen] = useState(false);
  const [selectedTemplateId, setSelectedTemplateId] = useState<string | undefined>();
  const [aiLoading, setAiLoading] = useState(false);

  const { data: conversations } = useQuery({
    queryKey: ["wa-conversations", activeProject?.id, search, statusFilter],
    enabled: Boolean(activeProject),
    refetchInterval: 10000,
    queryFn: async () => {
      const params: Record<string, string> = { project: activeProject!.id };
      if (search) params.search = search;
      if (statusFilter) params.status = statusFilter;
      return (await apiClient.get<PaginatedResponse<WhatsAppConversation>>("/whatsapp/conversations/", { params })).data.results;
    },
  });

  const activeConv = useMemo(
    () => (conversations || []).find((c) => c.id === selectedId) || (conversations || [])[0] || null,
    [conversations, selectedId]
  );

  const { data: messages } = useQuery({
    queryKey: ["wa-messages", activeConv?.id],
    enabled: Boolean(activeConv),
    refetchInterval: 8000,
    queryFn: async () =>
      (await apiClient.get<WhatsAppMessage[]>(`/whatsapp/conversations/${activeConv!.id}/messages/`)).data,
  });

  const { data: templates } = useQuery({
    queryKey: ["wa-templates", activeProject?.id],
    enabled: Boolean(activeProject),
    queryFn: async () =>
      (
        await apiClient.get<PaginatedResponse<WhatsAppTemplate>>("/whatsapp/templates/", {
          params: { project: activeProject!.id, status: "APPROVED" },
        })
      ).data.results,
  });

  const { data: members } = useQuery({
    queryKey: ["project-members", activeProject?.id],
    enabled: Boolean(activeProject),
    queryFn: async () =>
      (
        await apiClient.get<PaginatedResponse<{ user_detail: { id: string; full_name: string } }>>(
          "/memberships/project/",
          { params: { project: activeProject!.id, is_active: true } }
        )
      ).data.results,
  });

  const handleSendText = async () => {
    if (!activeConv || !messageText.trim()) return;
    try {
      await apiClient.post(`/whatsapp/conversations/${activeConv.id}/send/`, {
        message_type: "text",
        body: messageText,
      });
      setMessageText("");
      queryClient.invalidateQueries({ queryKey: ["wa-messages", activeConv.id] });
      queryClient.invalidateQueries({ queryKey: ["wa-conversations"] });
    } catch (err) {
      message.error(getApiErrorMessage(err));
    }
  };

  const handleSendTemplate = async () => {
    if (!activeConv || !selectedTemplateId) return;
    try {
      await apiClient.post(`/whatsapp/conversations/${activeConv.id}/send/`, {
        message_type: "template",
        template_id: selectedTemplateId,
        template_params: { "1": activeConv.lead_name },
      });
      setTemplateModalOpen(false);
      message.success("Template message queued/sent");
      queryClient.invalidateQueries({ queryKey: ["wa-messages", activeConv.id] });
    } catch (err) {
      message.error(getApiErrorMessage(err));
    }
  };

  const handleSuggestAI = async () => {
    if (!activeConv) return;
    setAiLoading(true);
    try {
      const res = await apiClient.post(`/whatsapp/conversations/${activeConv.id}/suggest-reply/`);
      if (res.data.reply) {
        setMessageText(res.data.reply);
        message.success(`AI suggested reply (${res.data.intent})`);
      }
    } catch (err) {
      message.warning(getApiErrorMessage(err));
    } finally {
      setAiLoading(false);
    }
  };

  const handleTakeover = async () => {
    if (!activeConv) return;
    try {
      await apiClient.post(`/whatsapp/conversations/${activeConv.id}/takeover/`);
      message.success("Human takeover active — AI responses stopped for this conversation");
      queryClient.invalidateQueries({ queryKey: ["wa-conversations"] });
    } catch (err) {
      message.error(getApiErrorMessage(err));
    }
  };

  const handleEnableAI = async (mode: "off" | "assist" | "auto") => {
    if (!activeConv) return;
    try {
      await apiClient.post(`/whatsapp/conversations/${activeConv.id}/enable-ai/`, { ai_mode: mode });
      message.success(`AI mode set to ${mode.toUpperCase()}`);
      queryClient.invalidateQueries({ queryKey: ["wa-conversations"] });
    } catch (err) {
      message.error(getApiErrorMessage(err));
    }
  };

  const handleAddNote = async () => {
    if (!activeConv || !noteText.trim()) return;
    try {
      await apiClient.post(`/whatsapp/conversations/${activeConv.id}/add-note/`, { note: noteText });
      setNoteText("");
      queryClient.invalidateQueries({ queryKey: ["wa-conversations"] });
    } catch (err) {
      message.error(getApiErrorMessage(err));
    }
  };

  const handleAssign = async (userId: string) => {
    if (!activeConv) return;
    try {
      await apiClient.post(`/whatsapp/conversations/${activeConv.id}/assign/`, { assigned_to: userId || null });
      queryClient.invalidateQueries({ queryKey: ["wa-conversations"] });
    } catch (err) {
      message.error(getApiErrorMessage(err));
    }
  };

  if (!activeProject) {
    return <Alert type="info" message="Select an active project to open the WhatsApp Centralized Inbox." />;
  }

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <Typography.Title level={4} className="!mb-0">
            WhatsApp Centralized Inbox — {activeProject.name}
          </Typography.Title>
          <Typography.Text type="secondary" className="text-xs">
            Official Meta Cloud API messaging, 24h customer service window tracking, and AI Assist / Human Takeover
          </Typography.Text>
        </div>
        <Link to="/whatsapp/settings">
          <Button size="small">WhatsApp Accounts & Templates</Button>
        </Link>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-3 min-h-[72vh]">
        {/* Left Panel: Conversation List */}
        <Card className="lg:col-span-3 flex flex-col" styles={{ body: { padding: 12 } }}>
          <div className="space-y-2 mb-3">
            <Input
              allowClear
              prefix={<Search size={14} className="text-slate-400" />}
              placeholder="Search lead or phone..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
            <Select
              allowClear
              className="w-full"
              placeholder="Filter status"
              value={statusFilter}
              onChange={setStatusFilter}
              options={[
                { label: "Open", value: "open" },
                { label: "Pending", value: "pending" },
                { label: "Resolved", value: "resolved" },
              ]}
            />
          </div>

          <div className="space-y-1.5 overflow-y-auto max-h-[60vh]">
            {!conversations || conversations.length === 0 ? (
              <Empty description="No WhatsApp conversations yet" />
            ) : (
              conversations.map((c) => {
                const isActive = activeConv?.id === c.id;
                return (
                  <div
                    key={c.id}
                    onClick={() => setSelectedId(c.id)}
                    className={`p-2.5 rounded-lg cursor-pointer border transition-colors ${
                      isActive
                        ? "bg-blue-50 border-blue-400 dark:bg-slate-800"
                        : "border-transparent hover:bg-slate-50 dark:hover:bg-slate-900"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-sm truncate">{c.lead_name || c.customer_name}</span>
                      <Badge count={c.unread_count} size="small" />
                    </div>
                    <div className="text-xs text-slate-500 truncate">{c.customer_phone}</div>
                    <div className="text-xs text-slate-600 truncate mt-1">{c.last_message_preview || "No messages yet"}</div>
                    <div className="flex items-center justify-between mt-1.5">
                      <Tag color={c.human_takeover ? "orange" : c.ai_mode === "auto" ? "green" : "blue"} className="m-0 text-[10px]">
                        {c.human_takeover ? "HUMAN TAKEOVER" : `AI ${c.ai_mode.toUpperCase()}`}
                      </Tag>
                      <span className="text-[10px] text-slate-400">
                        {c.last_message_at ? dayjs(c.last_message_at).format("HH:mm") : ""}
                      </span>
                    </div>
                  </div>
                );
              })
            )}
          </div>
        </Card>

        {/* Middle Panel: Chat Window */}
        <Card className="lg:col-span-6 flex flex-col" styles={{ body: { padding: 0, display: "flex", flexDirection: "column", height: "72vh" } }}>
          {!activeConv ? (
            <div className="flex-1 flex items-center justify-center">
              <Empty description="Select a conversation to view messages" />
            </div>
          ) : (
            <>
              <div className="p-3 border-b border-slate-200 dark:border-slate-800 flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Avatar className="bg-emerald-600">{activeConv.lead_name.charAt(0)}</Avatar>
                  <div>
                    <div className="font-semibold text-sm">{activeConv.lead_name}</div>
                    <div className="text-xs text-slate-500">
                      {activeConv.customer_phone} •{" "}
                      {activeConv.within_service_window ? (
                        <Tag color="green" className="text-[10px]">24h Window Open</Tag>
                      ) : (
                        <Tag color="orange" className="text-[10px]">Template Required (&gt;24h)</Tag>
                      )}
                    </div>
                  </div>
                </div>
                <Space size="small">
                  <Select
                    size="small"
                    value={activeConv.ai_mode}
                    onChange={(v) => handleEnableAI(v)}
                    style={{ width: 110 }}
                    options={[
                      { label: "AI OFF", value: "off" },
                      { label: "AI ASSIST", value: "assist" },
                      { label: "AI AUTO", value: "auto" },
                    ]}
                  />
                  {!activeConv.human_takeover && (
                    <Button size="small" danger icon={<Hand size={13} />} onClick={handleTakeover}>
                      Take Over
                    </Button>
                  )}
                </Space>
              </div>

              <div className="flex-1 p-4 overflow-y-auto space-y-3 bg-slate-50 dark:bg-slate-950">
                {(messages || []).map((m) => {
                  const isOut = m.direction === "outbound";
                  return (
                    <div key={m.id} className={`flex ${isOut ? "justify-end" : "justify-start"}`}>
                      <div
                        className={`max-w-[78%] rounded-xl px-3.5 py-2 shadow-xs ${
                          isOut
                            ? "bg-blue-600 text-white"
                            : "bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700"
                        }`}
                      >
                        {m.sender_type === "ai_agent" && (
                          <div className="text-[10px] opacity-80 flex items-center gap-1 mb-0.5">
                            <Bot size={11} /> AI Assistant
                          </div>
                        )}
                        <div className="text-sm whitespace-pre-wrap">{m.body}</div>
                        <div className={`flex items-center justify-end gap-1.5 mt-1 text-[10px] ${isOut ? "text-blue-100" : "text-slate-400"}`}>
                          <span>{dayjs(m.created_at).format("HH:mm")}</span>
                          {isOut && (
                            m.status === "read" ? <CheckCheck size={12} /> :
                            m.status === "delivered" ? <CheckCheck size={12} className="opacity-70" /> :
                            m.status === "failed" ? (
                              <span title={m.error_message || "Delivery failed"}>
                                <AlertCircle size={12} className="text-red-300" />
                              </span>
                            ) :
                            <Check size={12} />
                          )}
                        </div>
                        {m.status === "failed" && m.error_message && (
                          <div className="text-[10px] text-red-200 mt-0.5">{m.error_message}</div>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>

              {hasPermission("whatsapp.send") && (
                <div className="p-3 border-t border-slate-200 dark:border-slate-800 space-y-2">
                  <div className="flex items-center gap-2">
                    <Button size="small" icon={<Sparkles size={13} />} loading={aiLoading} onClick={handleSuggestAI}>
                      AI Suggest Reply
                    </Button>
                    <Button size="small" icon={<FileText size={13} />} onClick={() => setTemplateModalOpen(true)}>
                      Send Template
                    </Button>
                  </div>
                  <div className="flex gap-2">
                    <Input.TextArea
                      rows={2}
                      value={messageText}
                      onChange={(e) => setMessageText(e.target.value)}
                      placeholder="Type a WhatsApp reply..."
                    />
                    <Button type="primary" icon={<Send size={15} />} onClick={handleSendText}>
                      Send
                    </Button>
                  </div>
                </div>
              )}
            </>
          )}
        </Card>

        {/* Right Panel: Lead CRM Context & Notes */}
        <Card className="lg:col-span-3" title="CRM Lead Context" styles={{ body: { padding: 12 } }}>
          {!activeConv ? (
            <Empty description="No lead selected" />
          ) : (
            <div className="space-y-3 text-sm">
              <div>
                <Link to={`/leads/${activeConv.lead}`} className="font-semibold text-blue-600 hover:underline">
                  {activeConv.lead_name}
                </Link>
                <div className="text-xs text-slate-500">{activeConv.lead_company || "No Company"}</div>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-xs text-slate-500">Stage</span>
                <Tag color="blue">{activeConv.lead_stage || "New"}</Tag>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-xs text-slate-500">Qualification Score</span>
                <Tag color="green">{activeConv.lead_score}</Tag>
              </div>
              <div>
                <div className="text-xs text-slate-500 mb-1 flex items-center gap-1">
                  <UserCheck size={12} /> Conversation Owner
                </div>
                <Select
                  allowClear
                  size="small"
                  className="w-full"
                  value={activeConv.assigned_to || undefined}
                  onChange={handleAssign}
                  options={(members || []).map((m) => ({
                    label: m.user_detail.full_name,
                    value: m.user_detail.id,
                  }))}
                />
              </div>

              <Divider className="my-2" />

              <div>
                <div className="text-xs font-semibold mb-1.5 flex items-center gap-1">
                  <MessageSquare size={12} /> Internal Notes
                </div>
                <div className="space-y-1.5 max-h-36 overflow-y-auto mb-2">
                  {(activeConv.internal_notes || []).map((n, idx) => (
                    <div key={idx} className="p-2 rounded bg-amber-50 dark:bg-slate-800 text-xs">
                      <div className="font-semibold">{n.author}</div>
                      <div>{n.note}</div>
                    </div>
                  ))}
                </div>
                <div className="flex gap-1.5">
                  <Input
                    size="small"
                    placeholder="Add internal note..."
                    value={noteText}
                    onChange={(e) => setNoteText(e.target.value)}
                  />
                  <Button size="small" onClick={handleAddNote}>
                    Save
                  </Button>
                </div>
              </div>
            </div>
          )}
        </Card>
      </div>

      <Modal
        title="Send Approved WhatsApp Template"
        open={templateModalOpen}
        onCancel={() => setTemplateModalOpen(false)}
        onOk={handleSendTemplate}
      >
        <Select
          className="w-full"
          placeholder="Select an APPROVED template"
          value={selectedTemplateId}
          onChange={setSelectedTemplateId}
          options={(templates || []).map((t) => ({
            label: `${t.name} (${t.language}) — ${t.category}`,
            value: t.id,
          }))}
        />
      </Modal>
    </div>
  );
};
