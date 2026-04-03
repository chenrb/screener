import { useState, useEffect } from 'react';
import {
  Card,
  DatePicker,
  Select,
  Slider,
  Button,
  Table,
  Row,
  Col,
  Statistic,
  Spin,
  Alert,
  Typography,
  Tag,
  Input,
} from 'antd';
import { ReloadOutlined } from '@ant-design/icons';
import dayjs from 'dayjs';
import { usePullbackData } from '../../hooks/usePullbackData';
import { pullbackService } from '../../services/pullbackService';
import { sectorService } from '../../services/sectorService';
import type { PullbackResult } from '../../types/pullback';

const { Title } = Typography;

function fmtDate(d: string | null | undefined) {
  if (!d || d.length !== 8) return d || '-';
  return `${d.slice(0, 4)}-${d.slice(4, 6)}-${d.slice(6, 8)}`;
}

const RPS_PERIOD_OPTIONS = [
  { value: 250, label: 'RPS250' },
  { value: 120, label: 'RPS120' },
  { value: 50, label: 'RPS50' },
  { value: 20, label: 'RPS20' },
  { value: 10, label: 'RPS10' },
];

const RSI_PERIOD_OPTIONS = [
  { value: 14, label: 'RSI14' },
  { value: 6, label: 'RSI6' },
];

const MA_PERIOD_OPTIONS = [
  { value: 'ma5', label: 'MA5' },
  { value: 'ma10', label: 'MA10' },
  { value: 'ma20', label: 'MA20' },
  { value: 'ma30', label: 'MA30' },
];

export function Pullback() {
  const [rpsPeriod, setRpsPeriod] = useState(10);
  const [rpsThreshold, setRpsThreshold] = useState(85);
  const [rsiPeriod, setRsiPeriod] = useState(6);
  const [rsiMin, setRsiMin] = useState(30);
  const [rsiMax, setRsiMax] = useState(50);
  const [maPeriod, setMaPeriod] = useState<string>('ma10');
  const [selectedDate, setSelectedDate] = useState<string>();
  const [defaultDate, setDefaultDate] = useState<string>();
  const [sectors, setSectors] = useState<{ value: string; label: string }[]>([]);
  const [selectedSector, setSelectedSector] = useState<string | undefined>();
  const [searchKeywords, setSearchKeywords] = useState<string[]>([]);

  const { data, loading, error, fetchPullback } = usePullbackData();

  // 加载默认日期
  useEffect(() => {
    pullbackService.getStatus().then(status => {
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

  // 筛选数据
  const searchStr = searchKeywords.length > 0 ? searchKeywords.join(',') : undefined;
  useEffect(() => {
    fetchPullback({
      rps_period: rpsPeriod,
      rps_threshold: rpsThreshold,
      rsi_period: rsiPeriod,
      rsi_min: rsiMin,
      rsi_max: rsiMax,
      ma_period: maPeriod,
      sector_code: selectedSector,
      date: selectedDate,
      search: searchStr,
    });
  }, [rpsPeriod, rpsThreshold, rsiPeriod, rsiMin, rsiMax, maPeriod, selectedSector, selectedDate, searchStr, fetchPullback]);

  const handleRefresh = () => {
    fetchPullback({
      rps_period: rpsPeriod,
      rps_threshold: rpsThreshold,
      rsi_period: rsiPeriod,
      rsi_min: rsiMin,
      rsi_max: rsiMax,
      ma_period: maPeriod,
      sector_code: selectedSector,
      date: selectedDate,
      search: searchStr,
    });
  };

  const columns = [
    {
      title: '代码',
      dataIndex: 'code',
      key: 'code',
      width: 100,
    },
    {
      title: '名称',
      dataIndex: 'name',
      key: 'name',
      width: 90,
    },
    {
      title: '行业',
      dataIndex: 'sector_name',
      key: 'sector_name',
      width: 120,
      ellipsis: true,
    },
    {
      title: 'RPS',
      dataIndex: 'rps_value',
      key: 'rps_value',
      width: 70,
      render: (v: number | null) => (v !== null ? v.toFixed(1) : '-'),
      sorter: (a: PullbackResult, b: PullbackResult) => (a.rps_value || 0) - (b.rps_value || 0),
      defaultSortOrder: 'descend' as const,
    },
    {
      title: 'RSI',
      dataIndex: 'rsi_value',
      key: 'rsi_value',
      width: 70,
      render: (v: number | null) => (v !== null ? v.toFixed(1) : '-'),
      sorter: (a: PullbackResult, b: PullbackResult) => (a.rsi_value || 0) - (b.rsi_value || 0),
    },
    {
      title: '站上均线',
      dataIndex: 'ma_type',
      key: 'ma_type',
      width: 90,
      render: (v: string | null) => v ? v.toUpperCase() : '-',
    },
    {
      title: '均线值',
      dataIndex: 'ma_value',
      key: 'ma_value',
      width: 80,
      render: (v: number | null) => (v !== null ? v.toFixed(2) : '-'),
    },
    {
      title: '收盘价',
      dataIndex: 'close',
      key: 'close',
      width: 80,
      render: (v: number | null) => (v !== null ? v.toFixed(2) : '-'),
    },
    {
      title: '涨跌幅',
      dataIndex: 'pct_chg',
      key: 'pct_chg',
      width: 80,
      render: (v: number | null) => {
        if (v === null) return '-';
        const color = v > 0 ? '#f5222d' : v < 0 ? '#52c41a' : undefined;
        return <span style={{ color }}>{v.toFixed(2)}%</span>;
      },
      sorter: (a: PullbackResult, b: PullbackResult) => (a.pct_chg || 0) - (b.pct_chg || 0),
    },
    {
      title: '5日涨幅',
      dataIndex: 'pct_chg_5d',
      key: 'pct_chg_5d',
      width: 80,
      render: (v: number | null) => {
        if (v === null) return '-';
        const color = v > 0 ? '#f5222d' : v < 0 ? '#52c41a' : undefined;
        return <span style={{ color }}>{v.toFixed(2)}%</span>;
      },
      sorter: (a: PullbackResult, b: PullbackResult) => (a.pct_chg_5d || 0) - (b.pct_chg_5d || 0),
    },
    {
      title: '10日涨幅',
      dataIndex: 'pct_chg_10d',
      key: 'pct_chg_10d',
      width: 80,
      render: (v: number | null) => {
        if (v === null) return '-';
        const color = v > 0 ? '#f5222d' : v < 0 ? '#52c41a' : undefined;
        return <span style={{ color }}>{v.toFixed(2)}%</span>;
      },
      sorter: (a: PullbackResult, b: PullbackResult) => (a.pct_chg_10d || 0) - (b.pct_chg_10d || 0),
    },
    {
      title: '量比',
      dataIndex: 'volume_ratio',
      key: 'volume_ratio',
      width: 70,
      render: (v: number | null) => {
        if (v === null) return '-';
        const color = v < 1 ? '#52c41a' : undefined;
        return <span style={{ color }}>{v.toFixed(2)}</span>;
      },
      sorter: (a: PullbackResult, b: PullbackResult) => (a.volume_ratio || 0) - (b.volume_ratio || 0),
    },
  ];

  return (
    <div>
      <Title level={4}>强势回调选股</Title>

      {/* 股票搜索 */}
      <Card size="small" style={{ marginBottom: 8 }}>
        <Row gutter={8} align="middle">
          <Col>
            <Input.Search
              placeholder="股票名称/代码，回车添加"
              style={{ width: 280 }}
              onSearch={(val) => {
                val = val.trim();
                if (val && !searchKeywords.includes(val)) {
                  setSearchKeywords([...searchKeywords, val]);
                }
              }}
            />
          </Col>
          {searchKeywords.length > 0 && (
            <>
              {searchKeywords.map(kw => (
                <Col key={kw}>
                  <Tag
                    closable
                    onClose={() => setSearchKeywords(searchKeywords.filter(k => k !== kw))}
                    color="blue"
                  >
                    {kw}
                  </Tag>
                </Col>
              ))}
              <Col>
                <Tag style={{ cursor: 'pointer', borderStyle: 'dashed' }} onClick={() => setSearchKeywords([])}>
                  清空
                </Tag>
              </Col>
            </>
          )}
        </Row>
      </Card>

      {/* 筛选条件 */}
      <Card style={{ marginBottom: 16 }}>
        <Row gutter={16} align="middle">
          <Col span={3}>
            <div>RPS周期</div>
            <Select
              value={rpsPeriod}
              onChange={setRpsPeriod}
              options={RPS_PERIOD_OPTIONS}
              style={{ width: '100%' }}
            />
          </Col>
          <Col span={4}>
            <div>RPS阈值: {rpsThreshold}</div>
            <Slider min={50} max={100} value={rpsThreshold} onChange={setRpsThreshold} />
          </Col>
          <Col span={3}>
            <div>RSI周期</div>
            <Select
              value={rsiPeriod}
              onChange={setRsiPeriod}
              options={RSI_PERIOD_OPTIONS}
              style={{ width: '100%' }}
            />
          </Col>
          <Col span={3}>
            <div>RSI: {rsiMin}~{rsiMax}</div>
            <Slider
              range
              min={0}
              max={100}
              value={[rsiMin, rsiMax]}
              onChange={([min, max]) => { setRsiMin(min); setRsiMax(max); }}
            />
          </Col>
          <Col span={2}>
            <div>均线</div>
            <Select
              value={maPeriod}
              onChange={setMaPeriod}
              options={MA_PERIOD_OPTIONS}
              style={{ width: '100%' }}
            />
          </Col>
          <Col span={4}>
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
          <Col span={3}>
            <div>日期</div>
            <DatePicker
              placeholder="选择日期"
              defaultValue={defaultDate ? dayjs(defaultDate) : undefined}
              onChange={(_, dateString) =>
                setSelectedDate(dateString as string || undefined)
              }
              style={{ width: '100%' }}
            />
          </Col>
          <Col span={2}>
            <div>&nbsp;</div>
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
        <div style={{ marginTop: 8, color: '#888', fontSize: 12 }}>
          筛选条件：RPS ≥ 阈值（强势）+ RSI 在指定区间（回调）+ 收盘价 ≥ 均线（站上均线）+ 量比 &lt; 1（缩量）{searchKeywords.length > 0 && '　｜　搜索模式下仅按名称/代码匹配，不受筛选条件限制'}
        </div>
      </Card>

      {/* 统计信息 */}
      {data && (
        <Card style={{ marginBottom: 16 }}>
          <Row gutter={16}>
            <Col span={6}>
              <Statistic title="符合条件的股票" value={data.count} />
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
        <Card title="强势回调列表">
          <Table<PullbackResult>
            columns={columns}
            dataSource={data?.stocks || []}
            rowKey="code"
            pagination={{ pageSize: 20 }}
            size="small"
            scroll={{ x: 1060 }}
          />
        </Card>
      </Spin>
    </div>
  );
}
