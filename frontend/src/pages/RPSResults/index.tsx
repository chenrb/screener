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
  Select,
} from 'antd';
import { ReloadOutlined } from '@ant-design/icons';
import dayjs from 'dayjs';
import { useRPSData } from '../../hooks/useRPSData';
import { rpsService } from '../../services/rpsService';
import { sectorService } from '../../services/sectorService';
import type { RPSResult } from '../../types/rps';
import { IndustryChart } from './IndustryChart';

const { Title } = Typography;

function fmtDate(d: string | null | undefined) {
  if (!d || d.length !== 8) return d || '-';
  return `${d.slice(0, 4)}-${d.slice(4, 6)}-${d.slice(6, 8)}`;
}

export function RPSResults() {
  const [rps250Threshold, setRps250Threshold] = useState(0);
  const [rps120Threshold, setRps120Threshold] = useState(0);
  const [rps50Threshold, setRps50Threshold] = useState(0);
  const [rps20Threshold, setRps20Threshold] = useState(90);
  const [rps10Threshold, setRps10Threshold] = useState(90);
  const [selectedDate, setSelectedDate] = useState<string>();
  const [defaultDate, setDefaultDate] = useState<string>();
  const [sectors, setSectors] = useState<{ value: string; label: string }[]>([]);
  const [selectedSector, setSelectedSector] = useState<string | undefined>();

  const { data, loading, error, fetchStrongStocks } = useRPSData();

  // 加载最新交易日作为默认日期
  useEffect(() => {
    rpsService.getStatus().then(status => {
      if (status.latest_rps_date) {
        const d = status.latest_rps_date;
        const formatted = `${d.slice(0, 4)}-${d.slice(4, 6)}-${d.slice(6, 8)}`;
        setDefaultDate(formatted);
        setSelectedDate(formatted);
      }
    });
  }, []);

  // 加载行业列表
  useEffect(() => {
    sectorService.getSectors('证监会行业分类').then(data => {
      setSectors(data.map(s => ({ value: s.sector_code, label: s.sector_name })));
    });
  }, []);

  useEffect(() => {
    fetchStrongStocks({
      rps250: rps250Threshold,
      rps120: rps120Threshold,
      rps50: rps50Threshold,
      rps20: rps20Threshold,
      rps10: rps10Threshold,
      date: selectedDate,
      sector_code: selectedSector,
    });
  }, [rps250Threshold, rps120Threshold, rps50Threshold, rps20Threshold, rps10Threshold, selectedDate, selectedSector, fetchStrongStocks]);

  const handleRefresh = () => {
    fetchStrongStocks({
      rps250: rps250Threshold,
      rps120: rps120Threshold,
      rps50: rps50Threshold,
      rps20: rps20Threshold,
      rps10: rps10Threshold,
      date: selectedDate,
      sector_code: selectedSector,
    });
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
      sorter: (a: RPSResult, b: RPSResult) => (a.rps10 || 0) - (b.rps10 || 0),
    },
    {
      title: 'RPS20',
      dataIndex: 'rps20',
      key: 'rps20',
      width: 80,
      render: (v: number | null) => (v !== null ? v.toFixed(1) : '-'),
      sorter: (a: RPSResult, b: RPSResult) => (a.rps20 || 0) - (b.rps20 || 0),
    },
    {
      title: 'RPS50',
      dataIndex: 'rps50',
      key: 'rps50',
      width: 80,
      render: (v: number | null) => (v !== null ? v.toFixed(1) : '-'),
      sorter: (a: RPSResult, b: RPSResult) => (a.rps50 || 0) - (b.rps50 || 0),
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
        <Row gutter={24}>
          <Col span={8}>
            <div>RPS250 阈值: {rps250Threshold}</div>
            <Slider min={0} max={100} value={rps250Threshold} onChange={setRps250Threshold} />
          </Col>
          <Col span={8}>
            <div>RPS120 阈值: {rps120Threshold}</div>
            <Slider min={0} max={100} value={rps120Threshold} onChange={setRps120Threshold} />
          </Col>
          <Col span={8}>
            <div>RPS50 阈值: {rps50Threshold}</div>
            <Slider min={0} max={100} value={rps50Threshold} onChange={setRps50Threshold} />
          </Col>
        </Row>
        <Row gutter={24} align="middle" style={{ marginTop: 8 }}>
          <Col span={6}>
            <div>RPS20 阈值: {rps20Threshold}</div>
            <Slider min={0} max={100} value={rps20Threshold} onChange={setRps20Threshold} />
          </Col>
          <Col span={6}>
            <div>RPS10 阈值: {rps10Threshold}</div>
            <Slider min={0} max={100} value={rps10Threshold} onChange={setRps10Threshold} />
          </Col>
          <Col span={6}>
            <div>日期筛选</div>
            <DatePicker
              placeholder="选择日期"
              defaultValue={defaultDate ? dayjs(defaultDate) : undefined}
              onChange={(_, dateString) =>
                setSelectedDate(dateString as string || undefined)
              }
              style={{ width: '100%' }}
            />
          </Col>
          <Col span={6}>
            <div>行业筛选</div>
            <Select
              allowClear
              showSearch
              placeholder="全部行业"
              value={selectedSector}
              onChange={setSelectedSector}
              options={sectors}
              optionFilterProp="label"
              style={{ width: '100%' }}
            />
          </Col>
        </Row>
        <div style={{ marginTop: 8, textAlign: 'right' }}>
          <Button
            type="primary"
            icon={<ReloadOutlined />}
            onClick={handleRefresh}
            loading={loading}
          >
            刷新
          </Button>
        </div>
      </Card>

      {/* 统计信息 */}
      {data && (
        <Card style={{ marginBottom: 16 }}>
          <Row gutter={16}>
            <Col span={6}>
              <Statistic title="强势股数量" value={data.count} />
            </Col>
            <Col span={6}>
              <Statistic title="筛选日期" value={fmtDate(data.date)} />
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
