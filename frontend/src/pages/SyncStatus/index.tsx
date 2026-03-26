import { useEffect } from 'react';
import { Card, Table, Progress, Tag, Typography, Row, Col, Statistic, Badge } from 'antd';
import {
  CheckCircleOutlined,
  SyncOutlined,
  CloseCircleOutlined,
  ClockCircleOutlined,
} from '@ant-design/icons';
import { useSyncProgress } from '../../hooks/useWebSocket';
import { syncService } from '../../services/syncService';
import { useRequest } from 'ahooks';
import type { ProgressMessage } from '../../types/sync';

const { Title } = Typography;

const statusConfig = {
  pending: { color: 'default', icon: <ClockCircleOutlined />, text: '等待中' },
  running: { color: 'processing', icon: <SyncOutlined spin />, text: '运行中' },
  completed: { color: 'success', icon: <CheckCircleOutlined />, text: '已完成' },
  failed: { color: 'error', icon: <CloseCircleOutlined />, text: '失败' },
};

export function SyncStatus() {
  const { progress, isConnected } = useSyncProgress();

  const { data: syncStatus } = useRequest(
    () => syncService.getSyncStatus(),
    { pollingInterval: 5000 }
  );

  const { data: history, refresh: refreshHistory } = useRequest(
    () => syncService.getSyncHistory()
  );

  useEffect(() => {
    refreshHistory();
  }, [progress, refreshHistory]);

  const progressArray = Array.from(progress.values());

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
      render: (_: number, record: ProgressMessage) => (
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

      {/* WebSocket 连接状态 */}
      <Card style={{ marginBottom: 16 }}>
        <Row gutter={16}>
          <Col span={6}>
            <Statistic
              title="WebSocket 连接"
              value={isConnected ? '已连接' : '已断开'}
              prefix={
                <Badge
                  status={isConnected ? 'success' : 'error'}
                />
              }
            />
          </Col>
          <Col span={6}>
            <Statistic
              title="股票数量"
              value={syncStatus?.stocks_count || 0}
            />
          </Col>
          <Col span={6}>
            <Statistic
              title="行情记录数"
              value={syncStatus?.quotes_count || 0}
            />
          </Col>
          <Col span={6}>
            <Statistic
              title="最新交易日"
              value={syncStatus?.latest_trade_date || '-'}
            />
          </Col>
        </Row>
      </Card>

      {/* 当前任务 */}
      <Card title="当前任务" style={{ marginBottom: 16 }}>
        {progressArray.length === 0 ? (
          <div style={{ textAlign: 'center', color: '#999', padding: '20px' }}>
            暂无运行中的任务
          </div>
        ) : (
          <Table
            columns={columns}
            dataSource={progressArray}
            rowKey="task_id"
            pagination={false}
            size="small"
          />
        )}
      </Card>

      {/* 历史记录 */}
      <Card title="同步历史">
        <Table
          columns={columns}
          dataSource={history?.history || []}
          rowKey="task_id"
          pagination={{ pageSize: 10 }}
          size="small"
        />
      </Card>
    </div>
  );
}
