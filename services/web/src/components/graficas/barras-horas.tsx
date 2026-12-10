"use client";

import { Bar, BarChart, CartesianGrid, LabelList, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { AZUL } from "@/lib/colores";

export type FilaBarras = { grupo: string; horas: number; personas: number; /** Texto extra en el tooltip. */ nota?: string };

const entero = new Intl.NumberFormat("es-GT", { maximumFractionDigits: 0 });
const decimal = new Intl.NumberFormat("es-GT", { maximumFractionDigits: 1 });
const horas = { format: (v: number) => (Math.abs(v) < 10 ? decimal : entero).format(v) };

/** Barras horizontales de una sola serie (sin leyenda): horas al mes por grupo (perdidas o ahorradas). */
export function BarrasHoras({ filas, anchoEtiqueta = 120 }: { filas: FilaBarras[]; anchoEtiqueta?: number }) {
  const alto = Math.max(120, filas.length * 30 + 30);
  return (
    <ResponsiveContainer width="100%" height={alto}>
      <BarChart data={filas} layout="vertical" margin={{ top: 4, right: 48, bottom: 4, left: 4 }} barCategoryGap={2}>
        <CartesianGrid horizontal={false} stroke="var(--border)" />
        <XAxis type="number" tickFormatter={(v: number) => horas.format(v)} tick={{ fontSize: 12, fill: "var(--muted-foreground)" }}
          axisLine={false} tickLine={false} />
        <YAxis type="category" dataKey="grupo" width={anchoEtiqueta} tick={{ fontSize: 12, fill: "var(--foreground)" }}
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
                {f.nota && <p className="text-muted-foreground">{f.nota}</p>}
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
