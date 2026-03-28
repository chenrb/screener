import { Menu } from 'antd';
import {
  StockOutlined,
  LineChartOutlined,
  SyncOutlined,
  ControlOutlined,
} from '@ant-design/icons';
import { useNavigate, useLocation } from 'react-router-dom';

const menuItems = [
  {
    key: '/rps',
    icon: <StockOutlined />,
    label: 'RPS筛选',
  },
  {
    key: '/rsi',
    icon: <LineChartOutlined />,
    label: 'RSI信号',
  },
  {
    key: '/sync-status',
    icon: <SyncOutlined />,
    label: '同步状态',
  },
  {
    key: '/sync-control',
    icon: <ControlOutlined />,
    label: '同步控制',
  },
];

export function Sidebar() {
  const navigate = useNavigate();
  const location = useLocation();

  return (
    <Menu
      mode="inline"
      selectedKeys={[location.pathname]}
      items={menuItems}
      onClick={({ key }) => navigate(key)}
      style={{ height: '100%', borderRight: 0 }}
    />
  );
}
