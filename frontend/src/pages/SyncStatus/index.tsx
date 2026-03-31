import { Card, Table, Progress, Tag, Typography, Row, Col, Statistic, Spin } from 'antd';
import {
  CheckCircleOutlined,
  SyncOutlined,
  CloseCircleOutlined,
  ClockCircleOutlined,
} from '@ant-design/icons';
import { syncService } from '../../services/syncService';
import { useRequest } from 'ahooks';
import type { TaskDetail } from '../../types/sync';

const { Title } = Typography;

function fmtDate(d: string | null | undefined) {
  if (!d || d.length !== 8) return d || '-';
  return `${d.slice(0, 4)}-${d.slice(4, 6)}-${d.slice(6, 8)}`;
}

const statusConfig = {
  pending: { color: 'default', icon: <ClockCircleOutlined />, text: '等待中' },
  running: { color: 'processing', icon: <SyncOutlined spin />, text: '运行中' },
  completed: { color: 'success', icon: <CheckCircleOutlined />, text: '已完成' },
  failed: { color: 'error', icon: <CloseCircleOutlined />, text: '失败' },
};

export function SyncStatus() {
  const { data: syncStatus, loading: statusLoading } = useRequest(
    () => syncService.getSyncStatus(),
    { pollingInterval: 5000 }
  );

  const { data: history, loading: historyLoading } = useRequest(
    () => syncService.getSyncHistory(),
    { pollingInterval: 3000 }
  );

  const tasks: TaskDetail[] = history?.history || [];

  const columns = [
    {
      title: '任务ID',
      dataIndex: 'task_id',
      key: 'task_id',
      width: 200,
      ellipsis: true,
    },
    {
      title: '类型',
      dataIndex: 'task_type',
      key: 'task_type',
      width: 120,
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      width: 100,
      render: (status: keyof typeof statusConfig) => {
        const config = statusConfig[status];
        return (
          <Tag color={config.color} icon={config.icon}>
            {config.text}
          </Tag>
        );
      },
    },
    {
      title: '进度',
      dataIndex: 'progress',
      key: 'progress',
      width: 200,
      render: (_: number, record: TaskDetail) => (
        <Progress
          percent={record.progress}
          status={
            record.status === 'failed'
              ? 'exception'
              : record.status === 'completed'
              ? 'success'
              : 'active'
          }
          size="small"
        />
      ),
    },
    {
      title: '消息',
      dataIndex: 'message',
      key: 'message',
      ellipsis: true,
    },
  ];

  return (
    <div>
      <Title level={4}>同步状态监控</Title>

      <Spin spinning={statusLoading}>
        <Card style={{ marginBottom: 16 }}>
          <Row gutter={16}>
            <Col span={8}>
              <Statistic
                title="股票数量"
                value={syncStatus?.stocks_count || 0}
              />
            </Col>
            <Col span={8}>
              <Statistic
                title="行情记录数"
                value={syncStatus?.quotes_count || 0}
              />
            </Col>
            <Col span={8}>
              <Statistic
                title="最新交易日"
                value={fmtDate(syncStatus?.latest_trade_date)}
              />
            </Col>
          </Row>
        </Card>
      </Spin>

      <Card title="同步历史">
        <Table
          columns={columns}
          dataSource={tasks}
          rowKey="task_id"
          loading={historyLoading}
          pagination={{ pageSize: 10 }}
          size="small"
        />
      </Card>
    </div>
  );
}
