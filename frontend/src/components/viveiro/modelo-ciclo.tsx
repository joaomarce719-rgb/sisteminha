"use client";

import { useCallback, useEffect, useState } from "react";
import { Activity, Gauge, Loader2, RefreshCw, Target } from "lucide-react";
import {
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Scatter,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { modeloCicloApi } from "@/lib/api";
import { mensagemErro } from "@/lib/utils";
import type { CategoriaRisco, CurvaCrescimento, Otimizacao, RiscoFuzzy } from "@/lib/types";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { toast } from "@/components/ui/toast";
import { fmtMoney } from "@/components/insumos/lista-usos-insumo";

const RISCO: Record<CategoriaRisco, { rotulo: string; variante: "success" | "warning" | "destructive" }> = {
  BAIXO: { rotulo: "Risco baixo", variante: "success" },
  MEDIO: { rotulo: "Risco médio", variante: "warning" },
  ALTO: { rotulo: "Risco alto", variante: "destructive" },
};
const FONTE = { ajustado: "ajustado às biometrias", literatura: "com valores padrão provisórios" };
const TOOLTIP = { backgroundColor: "#ffffff", borderRadius: "12px", border: "1px solid #e2e8f0" };
const num = (v: number, casas = 2) => v.toLocaleString("pt-BR", { maximumFractionDigits: casas });

export function ModeloCiclo({ cicloId, ativo }: { cicloId: string; ativo: boolean }) {
  const [curva, setCurva] = useState<CurvaCrescimento | null>(null);
  const [otimizacao, setOtimizacao] = useState<Otimizacao | null>(null);
  const [risco, setRisco] = useState<RiscoFuzzy | null>(null);
  const [ocupado, setOcupado] = useState<"calibrar" | "otimizar" | "risco" | null>(null);
  const [falhou, setFalhou] = useState(false);

  const buscarCurva = useCallback(
    () =>
      modeloCicloApi.curva(cicloId).catch((err) => {
        toast.error("Curva de crescimento", mensagemErro(err, "Não foi possível carregar a curva."));
        return null;
      }),
    [cicloId]
  );

  useEffect(() => {
    let vivo = true;
    buscarCurva().then((c) => {
      if (!vivo) return;
      setCurva(c);
      setFalhou(c === null);
    });
    return () => {
      vivo = false;
    };
  }, [buscarCurva]);

  async function executar(acao: "calibrar" | "otimizar" | "risco") {
    setOcupado(acao);
    try {
      if (acao === "calibrar") {
        await modeloCicloApi.calibrar(cicloId);
        toast.success("Modelo calibrado", "Curva de crescimento e sobrevivência ajustadas aos dados do ciclo.");
        setOtimizacao(null);
        const nova = await buscarCurva();
        if (nova) setCurva(nova); // falhou ao recarregar: mantém a curva anterior na tela
      } else if (acao === "otimizar") {
        setOtimizacao(await modeloCicloApi.otimizar(cicloId));
      } else {
        setRisco(await modeloCicloApi.riscoFuzzy(cicloId));
      }
    } catch (err) {
      toast.error("Modelos do ciclo", mensagemErro(err, "Não foi possível concluir."));
    } finally {
      setOcupado(null);
    }
  }

  if (!curva && !falhou) {
    return (
      <div className="flex items-center justify-center py-16 text-slate-500 text-sm gap-2">
        <Loader2 className="w-4 h-4 animate-spin" /> Carregando modelo de crescimento...
      </div>
    );
  }

  const p = curva?.parametros;
  return (
    <div className="space-y-6">
      <Card>
        <CardHeader className="flex flex-row items-start justify-between gap-4 flex-wrap">
          <div>
            <CardTitle className="flex items-center gap-2">
              <Activity className="w-5 h-5 text-sky-600" /> Crescimento projetado × biometrias
            </CardTitle>
            {p && (
              <CardDescription>
                von Bertalanffy {FONTE[p.fonte_crescimento]}: W∞ = {num(p.l_inf, 1)} g, k = {num(p.k, 4)}/dia,
                t0 = {num(p.t0, 1)} · sobrevivência {FONTE[p.fonte_sobrevivencia]}: s0 = {num(p.s0 * 100, 1)}%,
                λ = {num(p.lambda_, 4)}/dia
                {p.id ? "" : " · ainda não gravado (calcule com o botão ao lado)"}
              </CardDescription>
            )}
          </div>
          <Button variant="outline" onClick={() => executar("calibrar")} disabled={ocupado !== null}>
            {ocupado === "calibrar" ? <Loader2 className="w-4 h-4 mr-2 animate-spin" /> : <RefreshCw className="w-4 h-4 mr-2" />}
            Calibrar com as biometrias
          </Button>
        </CardHeader>
        <CardContent>
          {curva && (
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <ComposedChart data={curva.curva} margin={{ top: 10, right: 20, left: 0, bottom: 5 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="dia" type="number" stroke="#64748b" fontSize={12} domain={[0, "dataMax"]}
                         label={{ value: "dias de cultivo", position: "insideBottomRight", offset: -2, fontSize: 11 }} />
                  <YAxis stroke="#64748b" fontSize={12} unit=" g" />
                  <Tooltip contentStyle={TOOLTIP} formatter={(v) => [`${num(Number(v))} g`, ""]}
                           labelFormatter={(d) => `Dia ${d}`} />
                  <Legend wrapperStyle={{ fontSize: "12px" }} />
                  <ReferenceLine x={curva.dia_atual} stroke="#94a3b8" strokeDasharray="4 4" label={{ value: "hoje", fontSize: 11 }} />
                  <Line dataKey="peso_g" name="Peso projetado" stroke="#0284c7" dot={false} strokeWidth={2} />
                  <Scatter data={curva.biometrias} dataKey="peso_g" name="Biometrias reais" fill="#f97316" />
                </ComposedChart>
              </ResponsiveContainer>
            </div>
          )}
        </CardContent>
      </Card>

      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader className="flex flex-row items-start justify-between gap-4 flex-wrap">
            <div>
              <CardTitle className="flex items-center gap-2">
                <Target className="w-5 h-5 text-emerald-600" /> ΔV × dia de despesca
              </CardTitle>
              <CardDescription>
                Ganho de esperar até cada dia em vez de despescar hoje; o dia ótimo sai da varredura em grade,
                conferida com minimize_scalar.
              </CardDescription>
            </div>
            <Button onClick={() => executar("otimizar")} disabled={ocupado !== null || !ativo}>
              {ocupado === "otimizar" && <Loader2 className="w-4 h-4 mr-2 animate-spin" />}
              Otimizar dia de despesca
            </Button>
          </CardHeader>
          <CardContent>
            {!ativo && <p className="text-sm text-slate-500">A otimização só roda em ciclo ativo.</p>}
            {otimizacao && (
              <>
                <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 mb-4 text-sm">
                  <div className="rounded-xl bg-emerald-50 border border-emerald-200 p-3">
                    <div className="text-xs text-emerald-700 font-semibold">Dia ótimo (grade)</div>
                    <div className="text-lg font-bold text-emerald-900">
                      Dia {otimizacao.dia_otimo}
                      <span className="text-xs font-medium"> (em {otimizacao.dia_otimo - otimizacao.dia_atual} dias)</span>
                    </div>
                    <div className="text-xs text-emerald-700">ΔV {fmtMoney(otimizacao.delta_v_max_rs)}</div>
                  </div>
                  <div className="rounded-xl bg-slate-50 border border-slate-200 p-3">
                    <div className="text-xs text-slate-600 font-semibold">Conferência (minimize_scalar)</div>
                    <div className="text-lg font-bold text-slate-900">Dia {otimizacao.dia_otimo_scalar}</div>
                    <div className={otimizacao.convergiu ? "text-xs text-emerald-700" : "text-xs text-red-600"}>
                      {otimizacao.convergiu ? "Convergiu (≤ 1 dia)" : "Não convergiu: confira a série"}
                    </div>
                  </div>
                </div>
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={otimizacao.serie} margin={{ top: 10, right: 20, left: 10, bottom: 5 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="dia" stroke="#64748b" fontSize={12} />
                      <YAxis stroke="#64748b" fontSize={12} tickFormatter={(v) => `R$ ${(v / 1000).toFixed(1)}k`} />
                      <Tooltip contentStyle={TOOLTIP} formatter={(v) => [fmtMoney(Number(v)), "ΔV"]}
                               labelFormatter={(d) => `Dia ${d}`} />
                      <ReferenceLine y={0} stroke="#94a3b8" />
                      <ReferenceLine x={otimizacao.dia_otimo} stroke="#10b981" strokeDasharray="4 4"
                                     label={{ value: "ótimo", fontSize: 11, fill: "#047857" }} />
                      <Line dataKey="delta_v_rs" name="ΔV" stroke="#0284c7" dot={false} strokeWidth={2} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
                <ul className="mt-3 text-xs text-slate-500 list-disc pl-4 space-y-0.5">
                  {otimizacao.premissas.map((t) => <li key={t}>{t}</li>)}
                </ul>
              </>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Gauge className="w-5 h-5 text-amber-600" /> Risco do lote (fuzzy)
            </CardTitle>
            <CardDescription>FCA, sobrevivência real × projetada e consumo de ração real × esperado.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            <Button variant="outline" className="w-full" onClick={() => executar("risco")} disabled={ocupado !== null}>
              {ocupado === "risco" && <Loader2 className="w-4 h-4 mr-2 animate-spin" />}
              Avaliar risco agora
            </Button>
            {risco && (
              <>
                <div className="flex items-center justify-between">
                  <Badge variant={RISCO[risco.categoria].variante} className="text-sm px-3 py-1">
                    {RISCO[risco.categoria].rotulo}
                  </Badge>
                  <span className="text-2xl font-bold text-slate-900">{num(risco.score, 1)}</span>
                </div>
                <dl className="text-sm grid grid-cols-2 gap-y-1">
                  <dt className="text-slate-500">FCA</dt><dd className="text-right">{num(risco.fca)}</dd>
                  <dt className="text-slate-500">Desvio sobrevivência</dt>
                  <dd className="text-right">{num(risco.desvio_sobrevivencia, 1)} p.p.</dd>
                  <dt className="text-slate-500">Variação da ração</dt>
                  <dd className="text-right">{num(risco.variacao_racao, 1)}%</dd>
                </dl>
                <ul className="text-xs text-slate-500 list-disc pl-4 space-y-0.5">
                  {risco.premissas.map((t) => <li key={t}>{t}</li>)}
                </ul>
              </>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
