"use client";

import { Bar, BarChart, CartesianGrid, LabelList, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { AZUL } from "@/lib/colores";

export type FilaBarras = { grupo: string; horas: number; personas: number };

const horas = new Intl.NumberFormat("es-GT", { maximumFractionDigits: 0 });

/** Barras horizontales de una sola serie (sin leyenda): horas al mes perdidas por grupo, de mayor a menor. */
export function BarrasHoras({ filas }: { filas: FilaBarras[] }) {
  const alto = Math.max(120, filas.length * 30 + 30);
  return (
    <ResponsiveContainer width="100%" height={alto}>
      <BarChart data={filas} layout="vertical" margin={{ top: 4, right: 48, bottom: 4, left: 4 }} barCategoryGap={2}>
        <CartesianGrid horizontal={false} stroke="var(--border)" />
        <XAxis type="number" tickFormatter={(v: number) => horas.format(v)} tick={{ fontSize: 12, fill: "var(--muted-foreground)" }}
          axisLine={false} tickLine={false} />
        <YAxis type="category" dataKey="grupo" width={120} tick={{ fontSize: 12, fill: "var(--foreground)" }}
          axisLine={false} tickLine={false} />
        <Tooltip
          cursor={{ fill: "var(--muted)" }}
          content={({ active, payload }) => {
            const f = active && payload?.[0]?.payload as FilaBarras | undefined;
            if (!f) return null;
            return (
              <div className="rounded-md border bg-popover px-3 py-2 text-xs text-popover-foreground shadow-sm">
                <p className="font-medium">{f.grupo}</p>
                <p className="tabular-nums">{horas.format(f.horas)} h al mes · {f.personas} personas</p>
              </div>
            );
          }}
        />
        <Bar dataKey="horas" fill={AZUL} radius={[0, 4, 4, 0]} isAnimationActive={false}>
          <LabelList dataKey="horas" position="right" formatter={(v) => horas.format(Number(v))}
            style={{ fontSize: 12, fill: "var(--muted-foreground)" }} />
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}
