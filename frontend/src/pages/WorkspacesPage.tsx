import React from "react";
import { Badge, Button, Card, Col, Empty, Row, Tag, Typography } from "antd";
import { ArrowRight, Building2, Clock, FolderKanban } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

export const WorkspacesPage: React.FC = () => {
  const { organizations, projects, activeOrg, activeProject, selectOrganization, selectProject } = useAuth();
  const navigate = useNavigate();

  const recentProjects = [...projects]
    .filter((p) => p.last_accessed_at)
    .sort((a, b) => new Date(b.last_accessed_at!).getTime() - new Date(a.last_accessed_at!).getTime())
    .slice(0, 4);

  return (
    <div className="space-y-6">
      <div>
        <Typography.Title level={4} className="!mb-1">
          Workspace Selection
        </Typography.Title>
        <Typography.Text type="secondary">
          Switch between your permitted organizations and projects. All data is strictly isolated per tenant.
        </Typography.Text>
      </div>

      {recentProjects.length > 0 && (
        <Card title={<span className="flex items-center gap-2"><Clock size={16} /> Recently Accessed Projects</span>}>
          <Row gutter={[12, 12]}>
            {recentProjects.map((p) => (
              <Col xs={24} sm={12} md={6} key={p.id}>
                <Card
                  size="small"
                  hoverable
                  onClick={() => {
                    selectProject(p.id);
                    navigate("/leads");
                  }}
                  className={activeProject?.id === p.id ? "border-blue-500" : ""}
                >
                  <div className="font-semibold text-sm">{p.name}</div>
                  <div className="text-xs text-slate-500">{p.organization_name}</div>
                  <Tag color="blue" className="mt-2">
                    {p.code}
                  </Tag>
                </Card>
              </Col>
            ))}
          </Row>
        </Card>
      )}

      <Card title={<span className="flex items-center gap-2"><Building2 size={16} /> Permitted Organizations</span>}>
        {organizations.length === 0 ? (
          <Empty description="No organizations assigned to your account" />
        ) : (
          <Row gutter={[16, 16]}>
            {organizations.map((org) => {
              const isSelected = activeOrg?.id === org.id;
              return (
                <Col xs={24} sm={12} lg={8} key={org.id}>
                  <Card
                    hoverable
                    onClick={() => selectOrganization(org.id)}
                    className={isSelected ? "border-blue-600 ring-1 ring-blue-500" : ""}
                  >
                    <div className="flex items-center justify-between">
                      <div>
                        <div className="font-semibold text-base">{org.name}</div>
                        <div className="text-xs text-slate-500">Code: {org.code}</div>
                      </div>
                      <Badge status={org.is_active ? "success" : "default"} text={org.is_active ? "Active" : "Inactive"} />
                    </div>
                    <div className="mt-3 flex items-center justify-between">
                      <Tag>{org.role_code || "member"}</Tag>
                      {isSelected && <Tag color="blue">Selected</Tag>}
                    </div>
                  </Card>
                </Col>
              );
            })}
          </Row>
        )}
      </Card>

      <Card
        title={
          <span className="flex items-center gap-2">
            <FolderKanban size={16} /> Projects in {activeOrg?.name || "Selected Organization"}
          </span>
        }
      >
        <Row gutter={[16, 16]}>
          {projects
            .filter((p) => !activeOrg || p.organization_id === activeOrg.id)
            .map((proj) => {
              const isSelected = activeProject?.id === proj.id;
              return (
                <Col xs={24} sm={12} lg={8} key={proj.id}>
                  <Card className={isSelected ? "border-blue-600 ring-1 ring-blue-500" : ""}>
                    <div className="flex items-start justify-between">
                      <div>
                        <div className="font-semibold text-base">{proj.name}</div>
                        <div className="text-xs text-slate-500">Code: {proj.code}</div>
                      </div>
                      <Tag color={proj.is_active ? "green" : "default"}>{proj.is_active ? "Active" : "Inactive"}</Tag>
                    </div>
                    <div className="mt-4 flex items-center justify-between">
                      <Tag color="purple">{proj.role_code}</Tag>
                      <Button
                        type={isSelected ? "primary" : "default"}
                        size="small"
                        icon={<ArrowRight size={14} />}
                        onClick={() => {
                          selectProject(proj.id);
                          navigate("/");
                        }}
                      >
                        {isSelected ? "Open Dashboard" : "Switch & Open"}
                      </Button>
                    </div>
                  </Card>
                </Col>
              );
            })}
        </Row>
      </Card>
    </div>
  );
};
