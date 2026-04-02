import { useState, useEffect } from 'react';
import {
  Card,
  DatePicker,
  Select,
  Switch,
  Button,
  Table,
  Row,
  Col,
  Statistic,
  Spin,
  Alert,
  Typography,
  Tag,
} from 'antd';
import { ReloadOutlined } from '@ant-design/icons';
import dayjs from 'dayjs';
import { useRSIData } from '../../hooks/useRSIData';
import { rsiService } from '../../services/rsiService';
import { sectorService } from '../../services/sectorService';
import type { RSISignalResult } from '../../types/rsi';
import { IndustryChart } from './IndustryChart';

const { Title } = Typography;

function fmtDate(d: string | null | undefined) {
  if (!d || d.length !== 8) return d || '-';
  return `${d.slice(0, 4)}-${d.slice(4, 6)}-${d.slice(6, 8)}`;
}

const SIGNAL_OPTIONS = [
  { value: 'all', label: '全部信号' },
  { value: 'golden_cross', label: '金叉' },
  { value: 'strong_golden', label: '强势金叉' },
  { value: 'rejected_death_cross', label: '拒绝死叉' },
  { value: 'oversold', label: '超卖' },
  { value: 'overbought', label: '超买' },
];

const SIGNAL_COLORS: Record<string, string> = {
  golden_cross: '#52c41a',
  strong_golden: '#1890ff',
  death_cross: '#f5222d',
  rejected_death_cross: '#722ed1',
  oversold: '#faad14',
  overbought: '#f5222d',
  none: '#d9d9d9',
};

const SIGNAL_LABELS: Record<string, string> = {
  golden_cross: '金叉',
  strong_golden: '强势金叉',
  death_cross: '死叉',
  rejected_death_cross: '拒绝死叉',
  oversold: '超卖',
  overbought: '超买',
  none: '无',
};

export function RSISignals() {
  const [signalType, setSignalType] = useState('all');
  const [above50, setAbove50] = useState(false);
  const [selectedDate, setSelectedDate] = useState<string>();
  const [defaultDate, setDefaultDate] = useState<string>();
  const [sectors, setSectors] = useState<{ value: string; label: string }[]>([]);
  const [selectedSector, setSelectedSector] = useState<string | undefined>();

  const { data, loading, error, fetchSignals } = useRSIData();

  // 加载最新交易日作为默认日期
  useEffect(() => {
    rsiService.getStatus().then(status => {
      if (status.latest_rsi_date) {
        const d = status.latest_rsi_date;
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
    fetchSignals({
      signal_type: signalType,
      rsi_above_50: above50 || undefined,
      date: selectedDate,
      sector_code: selectedSector,
    });
  }, [signalType, above50, selectedDate, selectedSector, fetchSignals]);

  const handleRefresh = () => {
    fetchSignals({
      signal_type: signalType,
      rsi_above_50: above50 || undefined,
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
      title: 'RSI6',
      dataIndex: 'rsi6',
      key: 'rsi6',
      width: 80,
      render: (v: number | null) => (v !== null ? v.toFixed(1) : '-'),
      sorter: (a: RSISignalResult, b: RSISignalResult) => (a.rsi6 || 0) - (b.rsi6 || 0),
    },
    {
      title: 'RSI14',
      dataIndex: 'rsi14',
      key: 'rsi14',
      width: 80,
      render: (v: number | null) => (v !== null ? v.toFixed(1) : '-'),
      sorter: (a: RSISignalResult, b: RSISignalResult) => (a.rsi14 || 0) - (b.rsi14 || 0),
      defaultSortOrder: 'descend' as const,
    },
    {
      title: '信号',
      dataIndex: 'signal',
      key: 'signal',
      width: 110,
      render: (signal: string) => (
        <Tag color={SIGNAL_COLORS[signal] || '#d9d9d9'}>
          {SIGNAL_LABELS[signal] || signal}
        </Tag>
      ),
    },
    {
      title: '50以上',
      dataIndex: 'is_above_50',
      key: 'is_above_50',
      width: 80,
      render: (v: boolean) => v ? '是' : '否',
    },
  ];

  const bullCount = data?.stocks.filter(s => s.is_above_50).length || 0;

  return (
    <div>
      <Title level={4}>RSI 信号筛选</Title>

      <Card style={{ marginBottom: 16 }}>
        <Row gutter={16} align="middle">
          <Col span={4}>
            <div>信号类型</div>
            <Select
              value={signalType}
              onChange={setSignalType}
              options={SIGNAL_OPTIONS}
              style={{ width: '100%' }}
            />
          </Col>
          <Col span={5}>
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
          <Col span={4}>
            <div>多头过滤 (RSI14 &gt; 50)</div>
            <Switch checked={above50} onChange={setAbove50} />
          </Col>
          <Col span={6}>
            <DatePicker
              placeholder="选择日期"
              defaultValue={defaultDate ? dayjs(defaultDate) : undefined}
              onChange={(_, dateString) =>
                setSelectedDate(dateString as string || undefined)
              }
              style={{ width: '100%' }}
            />
          </Col>
          <Col span={3}>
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

      {data && (
        <Card style={{ marginBottom: 16 }}>
          <Row gutter={16}>
            <Col span={6}>
              <Statistic title="信号数量" value={data.count} />
            </Col>
            <Col span={6}>
              <Statistic title="筛选日期" value={fmtDate(data.date)} />
            </Col>
            <Col span={6}>
              <Statistic
                title="多头占比"
                value={data.count > 0 ? ((bullCount / data.count) * 100).toFixed(1) + '%' : '0%'}
              />
            </Col>
          </Row>
        </Card>
      )}

      {error && (
        <Alert
          message="错误"
          description={error}
          type="error"
          showIcon
          style={{ marginBottom: 16 }}
        />
      )}

      <Spin spinning={loading}>
        <Row gutter={16}>
          <Col span={16}>
            <Card title="信号列表">
              <Table<RSISignalResult>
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
