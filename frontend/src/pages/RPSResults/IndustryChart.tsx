import { useMemo } from 'react';
import { PieChart, Pie, Cell, Tooltip, Legend, ResponsiveContainer } from 'recharts';
import type { RPSResult } from '../../types/rps';

const COLORS = [
  '#1890ff', '#52c41a', '#faad14', '#f5222d', '#722ed1',
  '#13c2c2', '#eb2f96', '#fa8c16', '#a0d911', '#2f54eb',
];

interface IndustryChartProps {
  stocks: RPSResult[];
}

export function IndustryChart({ stocks }: IndustryChartProps) {
  const chartData = useMemo(() => {
    const industryCount: Record<string, number> = {};

    stocks.forEach((stock) => {
      const industry = stock.sector_name || '未知';
      industryCount[industry] = (industryCount[industry] || 0) + 1;
    });

    return Object.entries(industryCount)
      .map(([name, value]) => ({ name, value }))
      .sort((a, b) => b.value - a.value)
      .slice(0, 10);
  }, [stocks]);

  if (chartData.length === 0) {
    return <div style={{ textAlign: 'center', color: '#999' }}>暂无数据</div>;
  }

  return (
    <ResponsiveContainer width="100%" height={300}>
      <PieChart>
        <Pie
          data={chartData}
          dataKey="value"
          nameKey="name"
          cx="50%"
          cy="50%"
          outerRadius={80}
          label={({ name, percent }) =>
            `${name} ${((percent || 0) * 100).toFixed(0)}%`
          }
          labelLine={false}
        >
          {chartData.map((_, index) => (
            <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
          ))}
        </Pie>
        <Tooltip
          formatter={(value) => [`${value} 只`, '数量']}
        />
        <Legend />
      </PieChart>
    </ResponsiveContainer>
  );
}
