import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

const TOOLTIP_STYLE = {
  backgroundColor: "#0B1220",
  border: "1px solid #1D2B3D",
  borderRadius: "10px",
  fontSize: "12px",
  color: "#E8F0FA",
};

export default function SensorChart({ readings = [], height = 260, mode = "magnitude" }) {
  const data = [...readings]
    .reverse()
    .slice(-30)
    .map((r, i) => ({
      time: r.server_timestamp
        ? new Date(r.server_timestamp).toLocaleTimeString([], {
            hour12: false,
            minute: "2-digit",
            second: "2-digit",
          })
        : `#${i + 1}`,
      accelG: Number(r.accel_magnitude_g?.toFixed(2) ?? 0),
      gyroScaled: Number(((r.gyro_magnitude_dps ?? 0) / 50).toFixed(2)),
      speedScaled: Number(((r.speed_kmh ?? 0) / 20).toFixed(2)),
      rawGyro: r.gyro_magnitude_dps ?? 0,
      rawSpeed: r.speed_kmh ?? 0,
      ax: Number(r.accel_x?.toFixed(2) ?? 0),
      ay: Number(r.accel_y?.toFixed(2) ?? 0),
      az: Number(r.accel_z?.toFixed(2) ?? 0),
      gx: Number(r.gyro_x?.toFixed(1) ?? 0),
      gy: Number(r.gyro_y?.toFixed(1) ?? 0),
      gz: Number(r.gyro_z?.toFixed(1) ?? 0),
    }));

  if (!data.length) {
    return (
      <div
        className="flex items-center justify-center text-xs text-[#91A1B7] border border-dashed border-[#1D2B3D] rounded-lg bg-[#0B1220]/50 px-4 text-center"
        style={{ height }}
      >
        No telemetry readings recorded yet. Connect an ESP32 device or run a labeled simulation scenario.
      </div>
    );
  }

  return (
    <div style={{ width: "100%", height }}>
      <ResponsiveContainer>
        <LineChart data={data} margin={{ top: 8, right: 16, left: 0, bottom: 4 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#1D2B3D" />
          <XAxis dataKey="time" stroke="#91A1B7" tick={{ fontSize: 10, fill: "#91A1B7" }} />
          <YAxis stroke="#91A1B7" tick={{ fontSize: 10, fill: "#91A1B7" }} />
          <Tooltip
            contentStyle={TOOLTIP_STYLE}
            formatter={(val, name, item) => {
              if (mode === "magnitude") {
                if (name === "Gyro (÷50 dps)") return [`${item.payload.rawGyro} dps`, "Gyro Magnitude"];
                if (name === "Speed (÷20 km/h)") return [`${item.payload.rawSpeed} km/h`, "Vehicle Speed"];
                return [`${val} g`, "Accel Magnitude"];
              }
              if (mode === "gyro") return [`${val} dps`, name];
              return [`${val} g`, name];
            }}
          />
          <Legend wrapperStyle={{ fontSize: "11px", color: "#91A1B7" }} />

          {mode === "accel" && (
            <>
              <Line type="monotone" dataKey="ax" name="Accel X (g)" stroke="#00D9F5" strokeWidth={2} dot={false} />
              <Line type="monotone" dataKey="ay" name="Accel Y (g)" stroke="#FFB020" strokeWidth={2} dot={false} />
              <Line type="monotone" dataKey="az" name="Accel Z (g)" stroke="#00D6A0" strokeWidth={2} dot={false} />
            </>
          )}
          {mode === "gyro" && (
            <>
              <Line type="monotone" dataKey="gx" name="Gyro X (dps)" stroke="#00D9F5" strokeWidth={2} dot={false} />
              <Line type="monotone" dataKey="gy" name="Gyro Y (dps)" stroke="#FFB020" strokeWidth={2} dot={false} />
              <Line type="monotone" dataKey="gz" name="Gyro Z (dps)" stroke="#FF4057" strokeWidth={2} dot={false} />
            </>
          )}
          {mode === "magnitude" && (
            <>
              <Line type="monotone" dataKey="accelG" name="Accel (g)" stroke="#FF4057" strokeWidth={2.2} dot={{ r: 2 }} />
              <Line type="monotone" dataKey="gyroScaled" name="Gyro (÷50 dps)" stroke="#00D9F5" strokeWidth={2} dot={false} />
              <Line type="monotone" dataKey="speedScaled" name="Speed (÷20 km/h)" stroke="#00D6A0" strokeWidth={1.8} dot={false} />
            </>
          )}
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
