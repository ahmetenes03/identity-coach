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

const DAY_FORMATTER = new Intl.DateTimeFormat("tr-TR", {
  weekday: "short",
});

const DATE_FORMATTER = new Intl.DateTimeFormat("tr-TR", {
  day: "numeric",
  month: "short",
});

function WeeklyChart({ days = [] }) {
  const chartData = days.map((day) => {
    const date = new Date(`${day.date}T00:00:00`);

    return {
      ...day,
      dayLabel: DAY_FORMATTER.format(date),
      dateLabel: DATE_FORMATTER.format(date),
    };
  });

  const hasAnyCheckIn = chartData.some(
    (day) => Number(day.total) > 0
  );

  if (chartData.length === 0) {
    return (
      <div className="weekly-chart">
        <div className="chart-header">
          <div>
            <h3>Son 7 Gün</h3>

            <p className="chart-description">
              Haftalık istatistik verisi henüz bulunmuyor.
            </p>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="weekly-chart">
      <div className="chart-header">
        <div>
          <h3>Son 7 Gün</h3>

          <p className="chart-description">
            Tamamlanan ve kaçırılan check-in sonuçlarının günlük
            dağılımı.
          </p>
        </div>
      </div>

      {!hasAnyCheckIn ? (
        <p className="chart-empty">
          Bu hafta henüz check-in yok — ilk kaydını bugün oluştur.
        </p>
      ) : (
        <div
          className="recharts-chart-container"
          role="img"
          aria-label="Son yedi günün tamamlanan ve kaçırılan check-in grafiği"
        >
          <ResponsiveContainer width="100%" height={300}>
            <BarChart
              data={chartData}
              margin={{
                top: 12,
                right: 12,
                left: -18,
                bottom: 0,
              }}
            >
              <CartesianGrid
                strokeDasharray="3 3"
                vertical={false}
              />

              <XAxis
                dataKey="dayLabel"
                tickLine={false}
                axisLine={false}
              />

              <YAxis
                allowDecimals={false}
                tickLine={false}
                axisLine={false}
              />

              <Tooltip
                cursor={{
                  fill: "rgba(79, 70, 229, 0.06)",
                }}
                labelFormatter={(_, payload) =>
                  payload?.[0]?.payload?.dateLabel ?? ""
                }
                formatter={(value, name) => [
                  value,
                  name,
                ]}
              />

              <Legend />

              <Bar
                dataKey="done"
                name="Yapıldı"
                fill="#4f46e5"
                radius={[6, 6, 0, 0]}
                maxBarSize={48}
              />

              <Bar
                dataKey="missed"
                name="Kaçırıldı"
                fill="#f59e0b"
                radius={[6, 6, 0, 0]}
                maxBarSize={48}
              />
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}

      <table className="sr-only">
        <caption>Son 7 günün check-in sayıları</caption>

        <thead>
          <tr>
            <th>Tarih</th>
            <th>Yapıldı</th>
            <th>Kaçırıldı</th>
          </tr>
        </thead>

        <tbody>
          {days.map((day) => (
            <tr key={day.date}>
              <td>{day.date}</td>
              <td>{day.done}</td>
              <td>{day.missed}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default WeeklyChart;