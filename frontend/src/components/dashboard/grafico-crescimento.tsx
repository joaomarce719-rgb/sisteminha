"use client";

import { useState } from "react";
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Card, CardContent } from "@/components/ui/card";
import { cn } from "@/lib/utils";
import { diasDesde } from "@/lib/pendencias";

export interface SerieCrescimento {
  id: string;
  viveiro: string;
  povoamento: string;
  medicoes: { data_medicao: string; peso_medio_g: number }[];
}

const fmtPeso = (v: number) => `${v.toLocaleString("pt-BR", { maximumFractionDigits: 1 })} g`;
const fmtData = (d: string) => d.slice(0, 10).split("-").reverse().join("/");

/** Peso médio das biometrias de um viveiro por vez, ao longo dos dias de cultivo. */
export function GraficoCrescimento({ series }: { series: SerieCrescimento[] }) {
  const [escolhido, setEscolhido] = useState("");
  const comDados = series.filter((s) => s.medicoes.length > 0);
  const serie = comDados.find((s) => s.id === escolhido) ?? comDados[0];
  if (!serie) return null;

  const pontos = serie.medicoes
    .map((m) => ({
      dia: diasDesde(serie.povoamento, m.data_medicao.slice(0, 10)),
      peso: m.peso_medio_g,
      data: fmtData(m.data_medicao),
    }))
    .sort((a, b) => a.dia - b.dia);

  return (
    <Card>
      <CardContent className="p-4 sm:p-6">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
          <div>
            <h2 className="text-base font-bold text-slate-900">Evolução da safra</h2>
            <p className="text-xs text-slate-500">Peso médio nas biometrias, por dia de cultivo</p>
          </div>
          {comDados.length > 1 && (
            <div className="flex flex-wrap gap-1.5">
              {comDados.map((s) => (
                <button
                  key={s.id}
                  type="button"
                  aria-pressed={s.id === serie.id}
                  onClick={() => setEscolhido(s.id)}
                  className={cn(
                    "rounded-lg border px-3 py-2 text-xs font-bold",
                    s.id === serie.id
                      ? "border-slate-900 bg-slate-900 text-white"
                      : "border-slate-200 bg-white text-slate-600"
                  )}
                >
                  {s.viveiro}
                </button>
              ))}
            </div>
          )}
        </div>

        <div className="mt-4 h-56 sm:h-64">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={pontos} margin={{ top: 8, right: 12, bottom: 0, left: 0 }}>
              <CartesianGrid stroke="#e2e8f0" vertical={false} />
              <XAxis
                dataKey="dia"
                type="number"
                domain={[0, "dataMax"]}
                tickFormatter={(d) => `${d}d`}
                tick={{ fontSize: 11, fill: "#64748b" }}
                stroke="#cbd5e1"
              />
              <YAxis
                tickFormatter={(v) => `${v} g`}
                tick={{ fontSize: 11, fill: "#64748b" }}
                width={42}
                axisLine={false}
                tickLine={false}
              />
              <Tooltip
                formatter={(v) => [fmtPeso(Number(v)), "Peso médio"]}
                labelFormatter={(d, p) => `Dia ${d}${p[0] ? ` · ${p[0].payload.data}` : ""}`}
                contentStyle={{ borderRadius: 12, borderColor: "#e2e8f0", fontSize: 12 }}
              />
              <Line
                type="linear"
                dataKey="peso"
                stroke="#0284c7"
                strokeWidth={2}
                dot={{ r: 4, fill: "#0284c7", stroke: "#fff", strokeWidth: 2 }}
                activeDot={{ r: 6 }}
                isAnimationActive={false}
              />
            </LineChart>
          </ResponsiveContainer>
        </div>

        <details className="mt-2 text-xs text-slate-600">
          <summary className="cursor-pointer py-1 font-semibold text-sky-700">Ver em tabela</summary>
          <table className="mt-1 w-full text-left tabular-nums">
            <thead className="text-slate-400">
              <tr><th className="py-1">Data</th><th>Dia</th><th className="text-right">Peso médio</th></tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {pontos.map((p) => (
                <tr key={p.data}><td className="py-1">{p.data}</td><td>{p.dia}</td><td className="text-right">{fmtPeso(p.peso)}</td></tr>
              ))}
            </tbody>
          </table>
        </details>
      </CardContent>
    </Card>
  );
}
