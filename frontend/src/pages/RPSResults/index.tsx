import { useState, useEffect } from 'react';
import {
  Card,
  DatePicker,
  Slider,
  Button,
  Table,
  Row,
  Col,
  Statistic,
  Spin,
  Alert,
  Typography,
} from 'antd';
import { ReloadOutlined } from '@ant-design/icons';
import { useRPSData } from '../../hooks/useRPSData';
import type { RPSResult } from '../../types/rps';
import { IndustryChart } from './IndustryChart';

const { Title } = Typography;

export function RPSResults() {
  const [rps250Threshold, setRps250Threshold] = useState(90);
  const [rps120Threshold, setRps120Threshold] = useState(90);
  const [selectedDate, setSelectedDate] = useState<string>();

  const { data, loading, error, fetchStrongStocks } = useRPSData();

  useEffect(() => {
    fetchStrongStocks(rps250Threshold, rps120Threshold, selectedDate);
  }, [rps250Threshold, rps120Threshold, selectedDate, fetchStrongStocks]);

  const handleRefresh = () => {
    fetchStrongStocks(rps250Threshold, rps120Threshold, selectedDate);
  };

  const columns = [
    {
      title: '代码',
      dataIndex: 'code',
      key: 'code',
      width: 120,
    },
    {
      title: '名称',
      dataIndex: 'name',
      key: 'name',
      width: 100,
    },
    {
      title: '行业',
      dataIndex: 'sector_name',
      key: 'sector_name',
      width: 150,
      ellipsis: true,
    },
    {
      title: 'RPS10',
      dataIndex: 'rps10',
      key: 'rps10',
      width: 80,
      render: (v: number | null) => (v !== null ? v.toFixed(1) : '-'),
    },
    {
      title: 'RPS20',
      dataIndex: 'rps20',
      key: 'rps20',
      width: 80,
      render: (v: number | null) => (v !== null ? v.toFixed(1) : '-'),
    },
    {
      title: 'RPS50',
      dataIndex: 'rps50',
      key: 'rps50',
      width: 80,
      render: (v: number | null) => (v !== null ? v.toFixed(1) : '-'),
    },
    {
      title: 'RPS120',
      dataIndex: 'rps120',
      key: 'rps120',
      width: 80,
      render: (v: number | null) => (v !== null ? v.toFixed(1) : '-'),
      sorter: (a: RPSResult, b: RPSResult) => (a.rps120 || 0) - (b.rps120 || 0),
      defaultSortOrder: 'descend' as const,
    },
    {
      title: 'RPS250',
      dataIndex: 'rps250',
      key: 'rps250',
      width: 80,
      render: (v: number | null) => (v !== null ? v.toFixed(1) : '-'),
      sorter: (a: RPSResult, b: RPSResult) => (a.rps250 || 0) - (b.rps250 || 0),
    },
  ];

  return (
    <div>
      <Title level={4}>RPS 强势股筛选</Title>

      {/* 控制面板 */}
      <Card style={{ marginBottom: 16 }}>
        <Row gutter={24} align="middle">
          <Col span={6}>
            <div>RPS250 阈值: {rps250Threshold}</div>
            <Slider
              min={50}
              max={100}
              value={rps250Threshold}
              onChange={setRps250Threshold}
            />
          </Col>
          <Col span={6}>
            <div>RPS120 阈值: {rps120Threshold}</div>
            <Slider
              min={50}
              max={100}
              value={rps120Threshold}
              onChange={setRps120Threshold}
            />
          </Col>
          <Col span={6}>
            <DatePicker
              placeholder="选择日期"
              onChange={(_, dateString) =>
                setSelectedDate(dateString as string)
              }
              style={{ width: '100%' }}
            />
          </Col>
          <Col span={6}>
            <Button
              type="primary"
              icon={<ReloadOutlined />}
              onClick={handleRefresh}
              loading={loading}
            >
              刷新
            </Button>
          </Col>
        </Row>
      </Card>

      {/* 统计信息 */}
      {data && (
        <Card style={{ marginBottom: 16 }}>
          <Row gutter={16}>
            <Col span={6}>
              <Statistic title="强势股数量" value={data.count} />
            </Col>
            <Col span={6}>
              <Statistic title="筛选日期" value={data.date} />
            </Col>
          </Row>
        </Card>
      )}

      {/* 错误提示 */}
      {error && (
        <Alert
          message="错误"
          description={error}
          type="error"
          showIcon
          style={{ marginBottom: 16 }}
        />
      )}

      {/* 数据展示 */}
      <Spin spinning={loading}>
        <Row gutter={16}>
          <Col span={16}>
            <Card title="强势股列表">
              <Table<RPSResult>
                columns={columns}
                dataSource={data?.stocks || []}
                rowKey="code"
                pagination={{ pageSize: 20 }}
                size="small"
                scroll={{ x: 800 }}
              />
            </Card>
          </Col>
          <Col span={8}>
            <Card title="行业分布">
              <IndustryChart stocks={data?.stocks || []} />
            </Card>
          </Col>
        </Row>
      </Spin>
    </div>
  );
}
