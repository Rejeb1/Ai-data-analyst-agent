import Plot from "react-plotly.js";
import type { Data, Layout } from "plotly.js";
import type { ChartSpec } from "../api/types";

export function ChartView({ chart }: { chart: ChartSpec }) {
  const data = (chart.data as Data[]) ?? [];
  const layout = (chart.layout as Partial<Layout>) ?? {};

  return (
    <div className="chart-view">
      <Plot
        data={data}
        layout={{ ...layout, autosize: true, margin: { t: 40, r: 20, l: 50, b: 50 } }}
        style={{ width: "100%", height: "360px" }}
        useResizeHandler
        config={{ displayModeBar: false, responsive: true }}
      />
    </div>
  );
}
