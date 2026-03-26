import { Layout, Typography } from 'antd';
import { StockOutlined } from '@ant-design/icons';

const { Header: AntHeader } = Layout;
const { Title } = Typography;

export function Header() {
  return (
    <AntHeader
      style={{
        display: 'flex',
        alignItems: 'center',
        background: '#001529',
        padding: '0 24px',
      }}
    >
      <StockOutlined style={{ fontSize: '24px', color: '#1890ff', marginRight: '12px' }} />
      <Title level={4} style={{ color: '#fff', margin: 0 }}>
        A股RPS选股工具
      </Title>
    </AntHeader>
  );
}
