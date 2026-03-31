import { useState } from 'react';
import {
  Card,
  Button,
  DatePicker,
  Switch,
  InputNumber,
  Row,
  Col,
  Typography,
  Space,
  message,
  Statistic,
  Spin,
} from 'antd';
import {
  SyncOutlined,
  StockOutlined,
  AppstoreOutlined,
} from '@ant-design/icons';
import dayjs from 'dayjs';
import { syncService } from '../../services/syncService';
import { useRequest } from 'ahooks';

const { Title, Text } = Typography;
const { RangePicker } = DatePicker;

function fmtDate(d: string | null | undefined) {
  if (!d || d.length !== 8) return d || '-';
  return `${d.slice(0, 4)}-${d.slice(4, 6)}-${d.slice(6, 8)}`;
}

export function SyncControl() {
  const [forceUpdate, setForceUpdate] = useState(false);
  const [maxWorkers, setMaxWorkers] = useState(5);
  const [dateRange, setDateRange] = useState<[string, string] | null>(null);

  const { data: syncStatus, loading: statusLoading, refresh } = useRequest(
    () => syncService.getSyncStatus()
  );

  const syncStockList = useRequest(
    () => syncService.syncStockList(forceUpdate),
    {
      manual: true,
      onSuccess: (data) => {
        message.success(`股票列表同步任务已创建: ${data.task_id}`);
        refresh();
      },
      onError: (e) => {
        message.error(`同步失败: ${e instanceof Error ? e.message : '未知错误'}`);
      },
    }
  );

  const syncDailyQuotes = useRequest(
    () =>
      syncService.syncDailyQuotes({
        start_date: dateRange?.[0],
        end_date: dateRange?.[1],
        force: forceUpdate,
        max_workers: maxWorkers,
      }),
    {
      manual: true,
      onSuccess: (data) => {
        message.success(`日线数据同步任务已创建: ${data.task_id}`);
        refresh();
      },
      onError: (e) => {
        message.error(`同步失败: ${e instanceof Error ? e.message : '未知错误'}`);
      },
    }
  );

  const syncSectors = useRequest(
    () => syncService.syncSectors(),
    {
      manual: true,
      onSuccess: (data) => {
        message.success(`板块数据同步任务已创建: ${data.task_id}`);
        refresh();
      },
      onError: (e) => {
        message.error(`同步失败: ${e instanceof Error ? e.message : '未知错误'}`);
      },
    }
  );

  return (
    <div>
      <Title level={4}>同步控制</Title>

      {/* 数据库状态 */}
      <Spin spinning={statusLoading}>
        <Card style={{ marginBottom: 16 }}>
          <Row gutter={16}>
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
                value={fmtDate(syncStatus?.latest_trade_date)}
              />
            </Col>
            <Col span={6}>
              <Statistic
                title="最后同步日期"
                value={fmtDate(syncStatus?.last_sync_date)}
              />
            </Col>
          </Row>
        </Card>
      </Spin>

      <Row gutter={16}>
        {/* 股票列表同步 */}
        <Col span={8}>
          <Card
            title={
              <Space>
                <StockOutlined />
                股票列表同步
              </Space>
            }
          >
            <Space direction="vertical" style={{ width: '100%' }}>
              <Text type="secondary">
                同步所有 A 股股票的基本信息和行业分类
              </Text>
              <div>
                <Text>强制更新：</Text>
                <Switch
                  checked={forceUpdate}
                  onChange={setForceUpdate}
                  size="small"
                />
              </div>
              <Button
                type="primary"
                icon={<SyncOutlined />}
                loading={syncStockList.loading}
                onClick={() => syncStockList.run()}
                block
              >
                开始同步
              </Button>
            </Space>
          </Card>
        </Col>

        {/* 板块数据同步 */}
        <Col span={8}>
          <Card
            title={
              <Space>
                <AppstoreOutlined />
                板块数据同步
              </Space>
            }
          >
            <Space direction="vertical" style={{ width: '100%' }}>
              <Text type="secondary">
                同步行业分类、沪深300、上证50、中证500 成分股
              </Text>
              <div style={{ height: 22 }} />
              <Button
                type="primary"
                icon={<SyncOutlined />}
                loading={syncSectors.loading}
                onClick={() => syncSectors.run()}
                block
              >
                开始同步
              </Button>
            </Space>
          </Card>
        </Col>
      </Row>

      {/* 日线数据同步 */}
      <Card
        title={
          <Space>
            <SyncOutlined />
            日线数据同步
          </Space>
        }
        style={{ marginTop: 16 }}
      >
        <Row gutter={24}>
          <Col span={8}>
            <div style={{ marginBottom: 8 }}>
              <Text>日期范围：</Text>
            </div>
            <RangePicker
              style={{ width: '100%' }}
              onChange={(_, dateStrings) =>
                setDateRange(dateStrings as [string, string])
              }
              defaultValue={[
                dayjs('2020-01-01'),
                dayjs(),
              ]}
            />
          </Col>
          <Col span={4}>
            <div style={{ marginBottom: 8 }}>
              <Text>并发数：</Text>
            </div>
            <InputNumber
              min={1}
              max={10}
              value={maxWorkers}
              onChange={(v) => setMaxWorkers(v || 5)}
              style={{ width: '100%' }}
            />
          </Col>
          <Col span={4}>
            <div style={{ marginBottom: 8 }}>
              <Text>强制全量：</Text>
            </div>
            <Switch
              checked={forceUpdate}
              onChange={setForceUpdate}
            />
          </Col>
          <Col span={4}>
            <div style={{ marginBottom: 8 }}>&nbsp;</div>
            <Button
              type="primary"
              icon={<SyncOutlined />}
              loading={syncDailyQuotes.loading}
              onClick={() => syncDailyQuotes.run()}
              style={{ width: '100%' }}
            >
              开始同步
            </Button>
          </Col>
        </Row>
        <div style={{ marginTop: 16 }}>
          <Text type="secondary">
            提示：并发数建议不超过 5，baostock API 限制。首次同步或数据缺失时建议强制全量更新。
          </Text>
        </div>
      </Card>
    </div>
  );
}
