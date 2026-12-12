import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { waveform } from "../data/demo";

export default function EEGChart({ sample = false }: { sample?: boolean }) {
  return (
    <div>
      {sample && (
        <div className="mb-3 inline-flex rounded-full bg-[#fff0d0] px-3 py-1 font-mono text-[9px] uppercase tracking-wider text-[#8b5f15]">
          Illustrative sample signal
        </div>
      )}
      <div className="h-[280px] w-full">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={waveform} margin={{ top: 10, right: 8, left: -20, bottom: 0 }}>
            <CartesianGrid stroke="#dfe5e1" strokeDasharray="2 5" vertical={false} />
            <XAxis
              dataKey="t"
              tick={{ fontSize: 10 }}
              stroke="#8a9691"
              tickLine={false}
              axisLine={false}
            />
            <YAxis
              tick={{ fontSize: 10 }}
              stroke="#8a9691"
              tickLine={false}
              axisLine={false}
              unit=" µV"
            />
            <Tooltip
              contentStyle={{ borderRadius: 16, border: "1px solid #e1e7e3", fontSize: 11 }}
            />
            <Line
              type="monotone"
              dataKey="fp1"
              name="Fp1"
              stroke="#136f63"
              dot={false}
              strokeWidth={1.6}
            />
            <Line
              type="monotone"
              dataKey="fp2"
              name="Fp2"
              stroke="#e1876f"
              dot={false}
              strokeWidth={1.3}
            />
            <Line
              type="monotone"
              dataKey="c3"
              name="C3"
              stroke="#7286a0"
              dot={false}
              strokeWidth={1.2}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
