import React, { useState } from "react";
import { Alert, Badge, Card, Empty, Modal, Form, Input, Skeleton, Tag, Typography, message } from "antd";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Clock, User } from "lucide-react";
import { Link } from "react-router-dom";
import { apiClient, getApiErrorMessage } from "../api/client";
import { useAuth } from "../context/AuthContext";
import type { Lead, PaginatedResponse, PipelineStage } from "../types";

export const KanbanPage: React.FC = () => {
  const { activeProject, hasPermission } = useAuth();
  const queryClient = useQueryClient();
  const [draggedLeadId, setDraggedLeadId] = useState<string | null>(null);
  const [lostModal, setLostModal] = useState<{ leadId: string; stageId: string } | null>(null);

  const { data: stages, isLoading: stagesLoading } = useQuery({
    queryKey: ["stages", activeProject?.id],
    enabled: Boolean(activeProject),
    queryFn: async () =>
      (
        await apiClient.get<PipelineStage[]>("/pipeline/stages/", {
          params: { project: activeProject!.id, is_active: true },
        })
      ).data,
  });

  const { data: leadsData, isLoading: leadsLoading } = useQuery({
    queryKey: ["kanban-leads", activeProject?.id],
    enabled: Boolean(activeProject),
    queryFn: async () =>
      (
        await apiClient.get<PaginatedResponse<Lead>>("/leads/", {
          params: { project: activeProject!.id, page_size: 200 },
        })
      ).data.results,
  });

  const executeStageMove = async (leadId: string, stageId: string, lostReason = "") => {
    try {
      await apiClient.post(`/leads/${leadId}/move-stage/`, {
        stage_id: stageId,
        lost_reason: lostReason,
      });
      message.success("Lead stage updated");
      queryClient.invalidateQueries({ queryKey: ["kanban-leads", activeProject?.id] });
    } catch (err) {
      message.error(getApiErrorMessage(err));
    }
  };

  const handleDrop = async (targetStage: PipelineStage) => {
    if (!draggedLeadId || !hasPermission("pipeline.move_stage")) return;
    const lead = (leadsData || []).find((l) => l.id === draggedLeadId);
    setDraggedLeadId(null);
    if (!lead || lead.stage === targetStage.id) return;

    if (targetStage.is_lost) {
      setLostModal({ leadId: lead.id, stageId: targetStage.id });
      return;
    }
    await executeStageMove(lead.id, targetStage.id);
  };

  if (!activeProject) {
    return <Alert type="info" message="Select an active project to view the Kanban pipeline." />;
  }

  if (stagesLoading || leadsLoading) {
    return <Skeleton active paragraph={{ rows: 10 }} />;
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <Typography.Title level={4} className="!mb-0.5">
            Pipeline Kanban — {activeProject.name}
          </Typography.Title>
          <Typography.Text type="secondary">
            Drag and drop leads between stages. Stage transitions are validated and logged on the backend.
          </Typography.Text>
        </div>
      </div>

      {!stages || stages.length === 0 ? (
        <Empty description="No pipeline stages configured" />
      ) : (
        <div className="flex gap-4 overflow-x-auto pb-4">
          {stages.map((stage) => {
            const stageLeads = (leadsData || []).filter((l) => l.stage === stage.id);
            return (
              <div
                key={stage.id}
                data-testid={`kanban-stage-${stage.code}`}
                onDragOver={(e) => e.preventDefault()}
                onDrop={() => handleDrop(stage)}
                className="w-72 shrink-0 rounded-xl bg-slate-100 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 flex flex-col max-h-[75vh]"
              >
                <div
                  className="p-3 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between rounded-t-xl"
                  style={{ borderTop: `4px solid ${stage.color}` }}
                >
                  <span className="font-semibold text-sm">{stage.name}</span>
                  <Badge count={stageLeads.length} showZero color={stage.color} />
                </div>

                <div className="p-2.5 space-y-2.5 overflow-y-auto kanban-column-scroll flex-1">
                  {stageLeads.length === 0 ? (
                    <div className="text-center text-xs text-slate-400 py-6">Drop leads here</div>
                  ) : (
                    stageLeads.map((lead) => (
                      <Card
                        key={lead.id}
                        size="small"
                        draggable={hasPermission("pipeline.move_stage")}
                        onDragStart={() => setDraggedLeadId(lead.id)}
                        className="cursor-grab active:cursor-grabbing shadow-xs hover:shadow-md transition-shadow"
                      >
                        <div className="flex items-start justify-between gap-2">
                          <Link to={`/leads/${lead.id}`} className="font-semibold text-sm text-blue-600 hover:underline">
                            {lead.full_name}
                          </Link>
                          <Tag className="m-0 text-[11px]">{lead.qualification_score}</Tag>
                        </div>
                        <div className="text-xs text-slate-500 truncate mt-0.5">{lead.company || lead.phone || lead.email}</div>
                        <div className="flex items-center justify-between mt-2.5 text-[11px] text-slate-500">
                          <span className="flex items-center gap-1 truncate">
                            <User size={12} /> {lead.owner_name || "Unassigned"}
                          </span>
                          <span className="flex items-center gap-1 shrink-0">
                            <Clock size={12} /> {lead.ageing_days}d
                          </span>
                        </div>
                      </Card>
                    ))
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}

      <Modal
        title="Mark Lead as Lost"
        open={Boolean(lostModal)}
        onCancel={() => setLostModal(null)}
        footer={null}
      >
        <Form
          layout="vertical"
          onFinish={async (vals: { lost_reason: string }) => {
            if (lostModal) {
              await executeStageMove(lostModal.leadId, lostModal.stageId, vals.lost_reason);
              setLostModal(null);
            }
          }}
        >
          <Form.Item name="lost_reason" label="Reason for Loss" rules={[{ required: true }]}>
            <Input.TextArea rows={3} placeholder="Budget constraint, selected competitor, etc." />
          </Form.Item>
          <button type="submit" className="w-full py-2 rounded bg-red-600 text-white font-medium border-0 cursor-pointer">
            Confirm Lost Stage
          </button>
        </Form>
      </Modal>
    </div>
  );
};
