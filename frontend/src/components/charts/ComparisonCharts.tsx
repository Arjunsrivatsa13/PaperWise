import React from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import type { NumericMetricSeries } from '../../types';
import { Card } from '../ui/DesignSystem';

const SERIES_COLORS = ['#7047D7', '#E88ABF', '#8C62E8', '#5E38C2', '#C2649D'];

export const ComparisonCharts: React.FC<{ seriesList: NumericMetricSeries[] }> = ({ seriesList }) => {
  if (!seriesList || seriesList.length === 0) return null;

  return (
    <div className="space-y-4">
      <h2 className="text-base font-semibold text-[#28243A]">
        Comparable Experimental Metrics
      </h2>
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {seriesList.map((series, idx) => {
          const chartData = series.points.map((pt) => ({
            name: pt.paper_title.length > 26 ? `${pt.paper_title.slice(0, 24)}…` : pt.paper_title,
            fullTitle: pt.paper_title,
            value: pt.value,
            unit: pt.unit,
            page: pt.page_number,
          }));
          return (
            <Card key={`${series.metric_name}-${idx}`}>
              <div className="mb-3">
                <h3 className="text-sm font-semibold text-[#28243A]">{series.metric_name}</h3>
                {series.dataset_or_context && (
                  <p className="text-xs text-[#817B91]">Context: {series.dataset_or_context}</p>
                )}
              </div>
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={chartData} margin={{ top: 10, right: 16, left: 0, bottom: 16 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E9E2F3" />
                    <XAxis
                      dataKey="name"
                      tick={{ fill: '#817B91', fontSize: 11 }}
                      axisLine={{ stroke: '#E9E2F3' }}
                    />
                    <YAxis
                      tick={{ fill: '#817B91', fontSize: 11 }}
                      axisLine={{ stroke: '#E9E2F3' }}
                    />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: '#FFFFFF',
                        borderColor: '#E9E2F3',
                        borderRadius: '10px',
                        color: '#28243A',
                        fontSize: '12px',
                      }}
                      formatter={(val: number, _name: string, props: { payload?: { unit?: string; page?: number } }) => [
                        `${val}${props.payload?.unit ? ` ${props.payload.unit}` : ''}${props.payload?.page ? ` (p. ${props.payload.page})` : ''}`,
                        series.metric_name,
                      ]}
                    />
                    <Bar dataKey="value" radius={[6, 6, 0, 0]}>
                      {chartData.map((_entry, cIdx) => (
                        <Cell key={cIdx} fill={SERIES_COLORS[cIdx % SERIES_COLORS.length]} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>
          );
        })}
      </div>
    </div>
  );
};
