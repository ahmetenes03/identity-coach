import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

const formatDate = (value) =>
  new Intl.DateTimeFormat("tr-TR", {
    day: "numeric",
    month: "long",
    year: "numeric",
  }).format(new Date(`${value}T00:00:00`));

function WeeklyChart({ data }) {
  const habits = data?.habits ?? [];
  const days = data?.days ?? [];

  if (!habits.length) {
    return (
      <p className="chart-empty">
        Bu hafta takip edilen alışkanlık yok.
      </p>
    );
  }

  return (
    <div className="weekly-chart">
      <div className="chart-header">
        <div>
          <h3>Pazartesi–Pazar</h3>

          <p className="chart-description">
            Yapmadım olarak işaretlenen ve check-in
            girilmeyen tekrarlar ayrı gösterilir. Bugünkü
            sonuçlar yalnızca check-in girildiğinde grafiğe
            eklenir; gelecek günler için veri gösterilmez.
          </p>
        </div>
      </div>

      <ResponsiveContainer
        width="100%"
        height={340}
      >
        <BarChart
          data={days}
          margin={{
            top: 15,
            right: 10,
            left: -15,
            bottom: 10,
          }}
        >
          <CartesianGrid
            strokeDasharray="3 3"
            vertical={false}
          />

          <XAxis
            dataKey="day"
            interval={0}
            tickLine={false}
            axisLine={false}
          />

          <YAxis
            allowDecimals={false}
            tickLine={false}
            axisLine={false}
          />

          <Tooltip
            labelFormatter={(_, payload) => {
              const item =
                payload?.[0]?.payload;

              return item
                ? `${item.day} · ${formatDate(
                    item.date
                  )}`
                : "";
            }}
            formatter={(value, name, item) => {
              const key = item.dataKey;

              const habitNames =
                item.payload?.[
                  `${key}_habits`
                ] ?? [];

              return [
                habitNames.length
                  ? `${value} (${habitNames.join(
                      ", "
                    )})`
                  : value,
                name,
              ];
            }}
          />

          <Legend />

          <Bar
            dataKey="done"
            name="Yapıldı"
            fill="#4f46e5"
            radius={[6, 6, 0, 0]}
          />

          <Bar
            dataKey="explicit_missed"
            name="Yapmadım"
            fill="#f59e0b"
            radius={[6, 6, 0, 0]}
          />

          <Bar
            dataKey="not_checked_in"
            name="Check-in yapılmadı"
            fill="#ef4444"
            radius={[6, 6, 0, 0]}
          />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export default WeeklyChart;