"use client";

import { useEffect, useState } from "react";
import {
  Utensils,
  Loader2,
  AlertTriangle,
  CheckCircle2,
  Sparkles,
} from "lucide-react";
import { ciclosApi, viveirosApi, manejosApi } from "@/lib/api";
import { mensagemErro } from "@/lib/utils";
import { hojeLocal } from "@/components/ui/data-lancamento";
import type { CicloProdutivo, Viveiro, RecomendacaoAlimentar, ManejoAlimentar } from "@/lib/types";
import { StepperCounter } from "@/components/ui/stepper-counter";
import { TrayRemnantSelector, type NivelSobra } from "@/components/ui/tray-remnant-selector";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import {
  ROTULO_CONFRONTO,
  ROTULO_STATUS_ALIMENTAR,
  VARIANTE_CONFRONTO,
  VARIANTE_STATUS_ALIMENTAR,
  explicacaoConfronto,
} from "@/lib/confronto";

// A tabela vale para o dia inteiro: sugere-se o que ainda falta lançar hoje
function racaoParaOTrato(rec: RecomendacaoAlimentar): number | null {
  const falta = rec.racao_diaria_sugerida_kg - (rec.racao_lancada_hoje_kg ?? 0);
  return falta > 0 ? arredondarKg(falta) : null;
}

const arredondarKg = (kg: number) => Math.max(0.1, Math.round(kg * 10) / 10);
const fmtKg = (kg: number) => kg.toLocaleString("pt-BR", { maximumFractionDigits: 1 });

function fmtDate(d: string) {
  // "AAAA-MM-DD" sem horário seria lido como UTC e apareceria no dia anterior
  return new Date(`${d}T00:00:00`).toLocaleDateString("pt-BR", { day: "2-digit", month: "2-digit" });
}

export default function ManejoPage() {
  const [viveiros, setViveiros] = useState<Viveiro[]>([]);
  const [ciclos, setCiclos] = useState<CicloProdutivo[]>([]);
  const [selectedCiclo, setSelectedCiclo] = useState("");
  const [recomendacao, setRecomendacao] = useState<RecomendacaoAlimentar | null>(null);
  const [manejos, setManejos] = useState<ManejoAlimentar[]>([]);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [success, setSuccess] = useState(false);
  const [error, setError] = useState("");

  const [racaoKg, setRacaoKg] = useState<number | null>(null);
  const [sobraNivel, setSobraNivel] = useState<NivelSobra>("SEM_SOBRA");
  const [mortos, setMortos] = useState("");

  useEffect(() => {
    async function load() {
      try {
        const [vivs, cycs] = await Promise.all([
          viveirosApi.listar(),
          ciclosApi.listar({ status_filtro: "ATIVO" }),
        ]);
        setViveiros(vivs);
        setCiclos(cycs);
        if (cycs.length > 0) setSelectedCiclo(cycs[0].id);
      } catch { } finally { setLoading(false); }
    }
    load();
  }, []);

  // Load recomendacao + last manejos when ciclo changes
  useEffect(() => {
    if (!selectedCiclo) return;
    let atual = true;
    async function loadCicloData() {
      try {
        const [rec, mans] = await Promise.all([
          manejosApi.recomendacao(selectedCiclo).catch(() => null),
          manejosApi.listar(selectedCiclo).catch(() => []),
        ]);
        if (!atual) return;
        setRecomendacao(rec);
        setManejos(mans);
        setRacaoKg(rec ? racaoParaOTrato(rec) : null);
      } catch { }
    }
    loadCicloData();
    return () => {
      atual = false;
    };
  }, [selectedCiclo]);

  const cicloAtual = ciclos.find((c) => c.id === selectedCiclo);
  const viveiroAtual = viveiros.find((v) => v.id === cicloAtual?.viveiro_id);

  // Atalhos do trato em fração do dia previsto para este viveiro (¼, ½ e o dia inteiro)
  const previstoDia = recomendacao?.racao_diaria_sugerida_kg ?? 0;
  const atalhosKg =
    previstoDia > 0 ? [...new Set([0.25, 0.5, 1].map((f) => arredondarKg(previstoDia * f)))] : undefined;
  const faltaHoje = recomendacao ? racaoParaOTrato(recomendacao) : null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedCiclo) {
      setError("Selecione um viveiro com ciclo ativo.");
      return;
    }
    if (racaoKg === null) {
      setError("Informe a ração deste trato.");
      return;
    }
    const totalHoje = (recomendacao?.racao_lancada_hoje_kg ?? 0) + racaoKg;
    if (
      previstoDia > 0 &&
      totalHoje > previstoDia * 1.5 &&
      !window.confirm(
        `Com este trato o viveiro recebe ${fmtKg(totalHoje)} kg hoje, e o previsto é ${fmtKg(previstoDia)} kg. Gravar mesmo assim?`
      )
    ) {
      return;
    }
    setError("");
    setSuccess(false);
    setSubmitting(true);
    try {
      await manejosApi.criar(selectedCiclo, {
        data_registro: hojeLocal(),
        quantidade_racao_kg: racaoKg,
        sobra_bandeja_nivel: sobraNivel,
        camaroes_mortos: mortos ? parseInt(mortos, 10) : null,
      });
      setSuccess(true);
      setMortos("");
      setRacaoKg(null); // o próximo trato exige novo toque
      setSobraNivel("SEM_SOBRA");
      // Refresh
      const [rec, mans] = await Promise.all([
        manejosApi.recomendacao(selectedCiclo).catch(() => null),
        manejosApi.listar(selectedCiclo).catch(() => []),
      ]);
      setRecomendacao(rec);
      setManejos(mans);
    } catch (err) {
      setError(mensagemErro(err, "Falha ao registrar manejo."));
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) {
    return (
      <div className="flex h-64 items-center justify-center">
        <Loader2 className="h-8 w-8 animate-spin text-sky-500" />
      </div>
    );
  }

  return (
    <div className="max-w-xl mx-auto space-y-5 pb-12">
      {/* ── Top Header Card (Inspirado nas imagens do Operador) ── */}
      <div className="rounded-3xl bg-gradient-to-br from-[#0c1527] to-[#152238] p-6 text-white shadow-xl border border-white/10">
        <div className="flex items-center justify-between mb-3">
          <div className="inline-flex items-center gap-1.5 rounded-full bg-emerald-500/20 px-3 py-1 text-xs font-bold text-emerald-300 border border-emerald-500/30">
            <span className="h-2 w-2 rounded-full bg-emerald-400 animate-pulse" />
            Módulo de Campo
          </div>
          <span className="text-xs text-slate-400 font-medium">
            {new Date().toLocaleDateString("pt-BR", { weekday: "short", day: "2-digit", month: "short" })}
          </span>
        </div>

        <h1 className="text-2xl font-black tracking-tight flex items-center gap-2.5">
          <Utensils className="h-6 w-6 text-sky-400" />
          Registro de Manejo
        </h1>
        <p className="text-xs text-slate-300 mt-1">
          Controle de arraçoamento diário e calibração das bandejas de alimentação.
        </p>
      </div>

      {/* ── Seletor de Viveiro Ativo ── */}
      <div className="rounded-2xl border border-slate-200/90 bg-white p-5 shadow-sm dark:border-white/10 dark:bg-[#151d2e]">
        <div className="flex items-center justify-between mb-2">
          <label className="text-xs font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
            Viveiro Selecionado
          </label>
          {cicloAtual && (
            <Badge variant="success">Lote #{cicloAtual.id.substring(0, 6)}</Badge>
          )}
        </div>

        <select
          value={selectedCiclo}
          onChange={(e) => {
            // Nada do viveiro anterior pode ser gravado neste
            setRecomendacao(null);
            setManejos([]);
            setRacaoKg(null);
            setMortos("");
            setSobraNivel("SEM_SOBRA");
            setSuccess(false);
            setError("");
            setSelectedCiclo(e.target.value);
          }}
          className="w-full rounded-xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm font-semibold text-slate-800 focus:border-sky-500 focus:outline-none dark:border-white/10 dark:bg-white/5 dark:text-white"
        >
          {ciclos.map((c) => {
            const v = viveiros.find((viv) => viv.id === c.viveiro_id);
            return (
              <option key={c.id} value={c.id} className="text-slate-900 bg-white dark:bg-slate-900 dark:text-white">
                {v?.identificacao || "Viveiro"} — Lote #{c.id.substring(0, 6)}
              </option>
            );
          })}
        </select>

        {viveiroAtual && cicloAtual && (
          <div className="mt-3 flex items-center justify-between text-xs text-slate-500 dark:text-slate-400 border-t border-slate-100 dark:border-white/5 pt-2.5">
            <span>Área: <strong className="text-slate-700 dark:text-slate-200">{(viveiroAtual.area_util_m2 / 10000).toFixed(1)} ha</strong></span>
            <span>População: <strong className="text-slate-700 dark:text-slate-200">{((cicloAtual.quantidade_pos_larvas ?? 0) / 1000).toFixed(0)}k PL</strong></span>
            <span>Status: <strong className="text-emerald-600 dark:text-emerald-400 font-bold">Ativo</strong></span>
          </div>
        )}
      </div>

      {/* ── Recomendação Clifford (1992) ── */}
      {recomendacao && (
        <div className="rounded-2xl border border-sky-200 bg-sky-50/70 p-4 text-sky-950 dark:border-sky-800/40 dark:bg-sky-950/20 dark:text-sky-200">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-sky-600 dark:text-sky-400" />
              <span className="text-xs font-bold uppercase tracking-wider text-sky-800 dark:text-sky-300">
                Prescrição Clifford (1992)
              </span>
            </div>
            {faltaHoje !== null && <button
              type="button"
              onClick={() => setRacaoKg(faltaHoje)}
              className="text-[11px] font-bold text-sky-700 underline hover:text-sky-900 dark:text-sky-300"
            >
              {(recomendacao.racao_lancada_hoje_kg ?? 0) > 0
                ? `Aplicar o que falta hoje (${fmtKg(faltaHoje)} kg)`
                : "Aplicar sugerido"}
            </button>}
          </div>

          <div className="mt-2.5 flex items-baseline justify-between">
            <div>
              <span className="text-2xl font-black text-sky-900 dark:text-white tabular-nums">
                {recomendacao.racao_diaria_sugerida_kg.toFixed(1)}
              </span>
              <span className="text-sm font-semibold text-sky-700 dark:text-sky-300 ml-1">kg/dia</span>
            </div>
            <span className="text-xs font-medium text-sky-700 dark:text-sky-400">
              Taxa alimentar: <strong>{recomendacao.taxa_clifford_pct.toFixed(2)}%</strong>
            </span>
          </div>

          {recomendacao.racao_tabela_dia_kg != null && (
            <div className="mt-3 border-t border-sky-200/70 pt-2.5 text-xs dark:border-sky-800/40">
              <div className="flex items-center justify-between gap-2">
                <span>
                  Tabela para hoje (dia inteiro): <strong>{recomendacao.racao_tabela_dia_kg.toFixed(1)} kg</strong>
                </span>
                {recomendacao.status_alimentar && (
                  <Badge variant={VARIANTE_STATUS_ALIMENTAR[recomendacao.status_alimentar]}>
                    {ROTULO_STATUS_ALIMENTAR[recomendacao.status_alimentar]}
                  </Badge>
                )}
              </div>
              <p className="mt-1 text-sky-700 dark:text-sky-400">
                Lançado hoje: <strong>{(recomendacao.racao_lancada_hoje_kg ?? 0).toFixed(1)} kg</strong>
                {recomendacao.consumo_vs_tabela_pct != null && <> ({recomendacao.consumo_vs_tabela_pct.toFixed(0)}% do previsto)</>}
              </p>
            </div>
          )}
        </div>
      )}

      {/* ── Confronto: vivos pela contagem de mortos × vivos pela alimentação ── */}
      {recomendacao?.confronto_vivos && (
        <div className="rounded-2xl border border-slate-200/90 bg-white p-4 shadow-sm dark:border-white/10 dark:bg-[#151d2e]">
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
              Vivos: contagem × alimentação
            </span>
            <Badge variant={VARIANTE_CONFRONTO[recomendacao.confronto_vivos.situacao]}>
              {ROTULO_CONFRONTO[recomendacao.confronto_vivos.situacao]}
            </Badge>
          </div>
          <div className="mt-3 grid grid-cols-3 gap-2 text-center text-xs">
            <div>
              <p className="text-slate-400">Pela contagem</p>
              <p className="text-base font-black tabular-nums text-slate-800 dark:text-white">
                {recomendacao.confronto_vivos.sobrevivencia_por_mortos_pct.toFixed(1)}%
              </p>
              <p className="text-[11px] text-slate-400">
                {recomendacao.confronto_vivos.mortos_acumulados.toLocaleString("pt-BR")} mortos
              </p>
            </div>
            <div>
              <p className="text-slate-400">Pela alimentação</p>
              <p className="text-base font-black tabular-nums text-slate-800 dark:text-white">
                {recomendacao.confronto_vivos.sobrevivencia_por_consumo_pct != null
                  ? `${recomendacao.confronto_vivos.sobrevivencia_por_consumo_pct.toFixed(1)}%`
                  : "—"}
              </p>
            </div>
            <div>
              <p className="text-slate-400">Estimada</p>
              <p className="text-base font-black tabular-nums text-sky-700 dark:text-sky-300">
                {recomendacao.confronto_vivos.sobrevivencia_estimada_pct.toFixed(1)}%
              </p>
            </div>
          </div>
          <p className="mt-2.5 text-[11px] text-slate-500 dark:text-slate-400">
            {explicacaoConfronto(recomendacao.confronto_vivos)}
          </p>
        </div>
      )}

      {/* ── Formulário Principal de Arraçoamento ── */}
      <form onSubmit={handleSubmit} className="space-y-4">
        {/* Stepper para Quantidade de Ração */}
        <StepperCounter
          label="Ração a Distribuir no Trato"
          unit="kg"
          value={racaoKg}
          step={0.5}
          min={0.1}
          max={500}
          onChange={(val) => setRacaoKg(val)}
          icon={Utensils}
          badge="Por Trato"
          helperText="A tabela vale para o dia inteiro: os tratos do dia se somam"
          quickAddOptions={atalhosKg}
        />

        {/* Seletor de Sobras em Bandeja */}
        <TrayRemnantSelector
          value={sobraNivel}
          onChange={(val) => setSobraNivel(val)}
        />

        {/* Camarões mortos encontrados pelo raçoador */}
        <div className="rounded-2xl border border-slate-200/90 bg-white p-5 shadow-sm dark:border-white/10 dark:bg-[#151d2e]">
          <label htmlFor="mortos" className="text-xs font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
            Camarões mortos encontrados
          </label>
          <input
            id="mortos"
            type="number"
            min={0}
            inputMode="numeric"
            value={mortos}
            onChange={(e) => setMortos(e.target.value)}
            placeholder="Opcional: conte os mortos vistos neste trato"
            className="mt-2 w-full rounded-xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm font-semibold text-slate-800 focus:border-sky-500 focus:outline-none dark:border-white/10 dark:bg-white/5 dark:text-white"
          />
          <p className="mt-1.5 text-[11px] text-slate-400">
            Entram na estimativa de sobrevivência junto com o consumo da ração.
          </p>
        </div>

        {/* Feedback de sucesso ou erro */}
        {success && (
          <div className="flex items-center gap-2.5 rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-3.5 text-xs font-bold text-emerald-600 dark:text-emerald-400">
            <CheckCircle2 className="h-5 w-5 shrink-0" />
            Manejo alimentar registrado com sucesso! Motor Fuzzy atualizado.
          </div>
        )}

        {error && (
          <div className="flex items-center gap-2.5 rounded-xl border border-red-500/30 bg-red-500/10 p-3.5 text-xs font-bold text-red-600 dark:text-red-400">
            <AlertTriangle className="h-5 w-5 shrink-0" />
            {error}
          </div>
        )}

        {/* Botão de Envio de Alta Visibilidade */}
        <Button
          type="submit"
          disabled={submitting}
          size="lg"
          className="w-full text-base font-bold shadow-lg shadow-sky-500/25 h-13"
        >
          {submitting ? (
            <div className="flex items-center gap-2">
              <Loader2 className="h-5 w-5 animate-spin" />
              Gravando Manejo...
            </div>
          ) : (
            <div className="flex items-center gap-2">
              <CheckCircle2 className="h-5 w-5" />
              Confirmar Registro de Manejo
            </div>
          )}
        </Button>
      </form>

      {/* ── Histórico Recente de Tratos ── */}
      <div className="rounded-2xl border border-slate-200/90 bg-white p-5 shadow-sm dark:border-white/10 dark:bg-[#151d2e]">
        <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400 mb-3">
          Últimos Lançamentos de Manejo
        </h3>

        {manejos.length === 0 ? (
          <p className="text-xs text-slate-400 italic">Nenhum manejo registrado para este ciclo ainda.</p>
        ) : (
          <div className="space-y-2.5">
            {manejos.slice(-4).reverse().map((m) => (
              <div
                key={m.id}
                className="flex items-center justify-between rounded-xl bg-slate-50 p-3 text-xs dark:bg-white/5"
              >
                <div className="flex items-center gap-3">
                  <div className="h-2 w-2 rounded-full bg-sky-500" />
                  <div>
                    <span className="font-bold text-slate-800 dark:text-slate-200">
                      {m.quantidade_racao_kg} kg
                    </span>
                    <p className="text-[11px] text-slate-400">
                      {fmtDate(m.data_registro)}
                      {m.camaroes_mortos ? ` · ${m.camaroes_mortos.toLocaleString("pt-BR")} mortos` : ""}
                    </p>
                  </div>
                </div>

                <Badge
                  variant={
                    m.sobra_bandeja_nivel === "SEM_SOBRA"
                      ? "success"
                      : m.sobra_bandeja_nivel === "SOBRA_LEVE"
                      ? "warning"
                      : "destructive"
                  }
                >
                  {m.sobra_bandeja_nivel === "SEM_SOBRA"
                    ? "Sem Sobra"
                    : m.sobra_bandeja_nivel === "SOBRA_LEVE"
                    ? "Pouca Sobra"
                    : "Muita Sobra"}
                </Badge>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
