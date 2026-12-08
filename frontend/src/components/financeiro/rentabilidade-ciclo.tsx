"use client";

import { useEffect, useState } from "react";
import { Landmark, Loader2, Plus, Trash2 } from "lucide-react";
import { basesPatrimoniaisApi, ciclosApi } from "@/lib/api";
import { mensagemErro } from "@/lib/utils";
import type { BasePatrimonial, FinanceiroCiclo } from "@/lib/types";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { hojeLocal } from "@/components/ui/data-lancamento";
import { toast } from "@/components/ui/toast";
import { fmtData, fmtMoney, fmtQtd } from "@/components/insumos/lista-usos-insumo";

const pct = (v: number | null) => (v === null ? "Indisponível" : `${fmtQtd(v)}%`);

function Indicador({ rotulo, valor, base }: { rotulo: string; valor: number | null; base: string }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-slate-50 p-3">
      <p className="text-[11px] font-bold uppercase tracking-wider text-slate-500">{rotulo}</p>
      <p className={`text-xl font-black tabular-nums ${valor === null ? "text-slate-400" : "text-slate-900"}`}>
        {pct(valor)}
      </p>
      <p className="text-[11px] text-slate-500">{base}</p>
    </div>
  );
}

/** ROA e ROE do ciclo (RF-019): lucro operacional e líquido sobre o ativo e o patrimônio da organização.
 *  Use `key` com o ciclo e o lucro líquido salvo para o campo recomeçar do valor gravado. */
export function RentabilidadeCiclo({
  cicloId,
  dados,
  onMudou,
}: {
  cicloId: string;
  dados: FinanceiroCiclo;
  onMudou: () => void;
}) {
  const r = dados.rentabilidade;
  const [lucroLiquido, setLucroLiquido] = useState(r.lucro_liquido_rs?.toString() ?? "");
  const [salvando, setSalvando] = useState(false);
  const [mostrarBases, setMostrarBases] = useState(false);

  const salvarLucro = async (valor: number | null) => {
    setSalvando(true);
    try {
      await ciclosApi.informarLucroLiquido(cicloId, valor);
      toast.success(valor === null ? "Lucro líquido removido" : "Lucro líquido salvo");
      onMudou();
    } catch (err) {
      toast.error("Não foi possível salvar o lucro líquido", mensagemErro(err, "Tente novamente"));
    } finally {
      setSalvando(false);
    }
  };

  const semBase = r.base_data_referencia === null;
  const textoBase = semBase
    ? dados.definitivo
      ? "Sem ativo e patrimônio cadastrados até a despesca final"
      : "Sem ativo e patrimônio cadastrados até hoje"
    : `Ativo ${fmtMoney(r.ativo_total_rs ?? 0)} · Patrimônio ${fmtMoney(r.patrimonio_liquido_rs ?? 0)} (em ${fmtData(r.base_data_referencia!)})`;

  return (
    <Card>
      <CardHeader className="pb-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <CardTitle className="text-base flex items-center gap-2">
            <Landmark className="w-4 h-4 text-sky-600" />
            Rentabilidade (ROA e ROE)
          </CardTitle>
          <Button variant="outline" size="sm" onClick={() => setMostrarBases(true)}>
            Ativo e patrimônio
          </Button>
        </div>
        <p className={`text-xs ${semBase ? "text-amber-700" : "text-slate-500"}`}>{textoBase}</p>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
          <Indicador rotulo="ROA operacional" valor={r.roa_operacional_pct} base="Lucro operacional ÷ ativo total" />
          <Indicador rotulo="ROE operacional" valor={r.roe_operacional_pct} base="Lucro operacional ÷ patrimônio" />
          <Indicador rotulo="ROA líquido" valor={r.roa_liquido_pct} base="Lucro líquido ÷ ativo total" />
          <Indicador rotulo="ROE líquido" valor={r.roe_liquido_pct} base="Lucro líquido ÷ patrimônio" />
        </div>

        <p className="text-xs text-slate-600">
          Lucro operacional ({dados.definitivo ? "definitivo" : "parcial, até hoje"}):{" "}
          <strong className="tabular-nums">{fmtMoney(r.lucro_operacional_rs)}</strong> = receita das vendas − custos
          lançados.
        </p>

        {dados.definitivo ? (
          <form
            className="flex flex-wrap items-end gap-2"
            onSubmit={(e) => {
              e.preventDefault();
              salvarLucro(lucroLiquido.trim() === "" ? null : parseFloat(lucroLiquido));
            }}
          >
            <div>
              <Label htmlFor="lucro-liquido" className="text-xs">
                Lucro líquido do ciclo (R$)
              </Label>
              <Input
                id="lucro-liquido"
                type="number"
                step="0.01"
                value={lucroLiquido}
                onChange={(e) => setLucroLiquido(e.target.value)}
                placeholder="Após impostos e demais despesas"
                className="w-64"
              />
            </div>
            <Button type="submit" size="sm" disabled={salvando}>
              {salvando && <Loader2 className="w-4 h-4 animate-spin" />} Salvar
            </Button>
          </form>
        ) : (
          <p className="text-xs text-slate-500">O lucro líquido é informado depois de encerrar o ciclo.</p>
        )}
      </CardContent>

      <BasesPatrimoniais open={mostrarBases} onClose={() => setMostrarBases(false)} onMudou={onMudou} />
    </Card>
  );
}

function BasesPatrimoniais({ open, onClose, onMudou }: { open: boolean; onClose: () => void; onMudou: () => void }) {
  const [bases, setBases] = useState<BasePatrimonial[] | null>(null);
  const [form, setForm] = useState({ data_referencia: hojeLocal(), ativo_total_rs: "", patrimonio_liquido_rs: "", observacao: "" });
  const [enviando, setEnviando] = useState(false);

  const carregar = () =>
    basesPatrimoniaisApi
      .listar()
      .then(setBases)
      .catch((err) => toast.error("Não foi possível carregar ativo e patrimônio", mensagemErro(err, "Tente novamente")));

  useEffect(() => {
    if (open) carregar();
  }, [open]);

  const criar = async (e: React.FormEvent) => {
    e.preventDefault();
    setEnviando(true);
    try {
      await basesPatrimoniaisApi.criar({
        data_referencia: form.data_referencia,
        ativo_total_rs: parseFloat(form.ativo_total_rs),
        patrimonio_liquido_rs: parseFloat(form.patrimonio_liquido_rs),
        observacao: form.observacao.trim() || null,
      });
      toast.success("Ativo e patrimônio registrados");
      setForm({ data_referencia: hojeLocal(), ativo_total_rs: "", patrimonio_liquido_rs: "", observacao: "" });
      await carregar();
      onMudou();
    } catch (err) {
      toast.error("Não foi possível registrar", mensagemErro(err, "Tente novamente"));
    } finally {
      setEnviando(false);
    }
  };

  const excluir = async (b: BasePatrimonial) => {
    if (!confirm(`Excluir o registro de ${fmtData(b.data_referencia)}?`)) return;
    try {
      await basesPatrimoniaisApi.excluir(b.id);
      await carregar();
      onMudou();
    } catch (err) {
      toast.error("Não foi possível excluir", mensagemErro(err, "Tente novamente"));
    }
  };

  return (
    <Dialog
      open={open}
      onOpenChange={(v) => !v && onClose()}
      title="Ativo total e patrimônio líquido"
      description="Valores do balanço da organização. Cada ciclo usa o registro mais recente até a sua despesca final (ou até hoje, se ainda estiver em curso)."
    >
      <form onSubmit={criar} className="grid grid-cols-2 gap-3">
        <div>
          <Label htmlFor="base-data" className="text-xs">Data de referência</Label>
          <Input id="base-data" type="date" required max={hojeLocal()} value={form.data_referencia}
            onChange={(e) => setForm({ ...form, data_referencia: e.target.value })} />
        </div>
        <div>
          <Label htmlFor="base-obs" className="text-xs">Observação (opcional)</Label>
          <Input id="base-obs" maxLength={200} value={form.observacao}
            onChange={(e) => setForm({ ...form, observacao: e.target.value })} placeholder="Ex.: balanço 2025" />
        </div>
        <div>
          <Label htmlFor="base-ativo" className="text-xs">Ativo total (R$)</Label>
          <Input id="base-ativo" type="number" step="0.01" min="0.01" required value={form.ativo_total_rs}
            onChange={(e) => setForm({ ...form, ativo_total_rs: e.target.value })} />
        </div>
        <div>
          <Label htmlFor="base-pl" className="text-xs">Patrimônio líquido (R$)</Label>
          <Input id="base-pl" type="number" step="0.01" min="0.01" required value={form.patrimonio_liquido_rs}
            onChange={(e) => setForm({ ...form, patrimonio_liquido_rs: e.target.value })} />
        </div>
        <div className="col-span-2 flex justify-end">
          <Button type="submit" size="sm" disabled={enviando}>
            {enviando ? <Loader2 className="w-4 h-4 animate-spin" /> : <Plus className="w-4 h-4" />} Registrar
          </Button>
        </div>
      </form>

      <div className="mt-4 border-t border-slate-100 pt-3">
        {bases === null ? (
          <Loader2 className="w-5 h-5 text-sky-500 animate-spin mx-auto" />
        ) : bases.length === 0 ? (
          <p className="text-center text-xs text-slate-400 py-3">Nenhum registro ainda.</p>
        ) : (
          <ul className="divide-y divide-slate-100">
            {bases.map((b, i) => (
              <li key={b.id} className="py-2 flex items-center justify-between gap-2 text-xs">
                <span className="flex items-center gap-2 font-semibold text-slate-700">
                  {fmtData(b.data_referencia)}
                  {i === 0 && <Badge variant="success">Mais recente</Badge>}
                </span>
                <span className="text-slate-600 tabular-nums">
                  Ativo {fmtMoney(b.ativo_total_rs)} · PL {fmtMoney(b.patrimonio_liquido_rs)}
                  {b.observacao && <span className="text-slate-400"> · {b.observacao}</span>}
                </span>
                <button type="button" onClick={() => excluir(b)} aria-label={`Excluir registro de ${fmtData(b.data_referencia)}`}
                  className="text-slate-400 hover:text-red-600">
                  <Trash2 className="w-4 h-4" />
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </Dialog>
  );
}
