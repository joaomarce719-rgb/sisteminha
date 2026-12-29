"use client";

import { useEffect, useState } from "react";
import { Loader2, Package, Pencil, ShoppingCart, Trash2 } from "lucide-react";
import { insumosApi } from "@/lib/api";
import { cn, fmtData, fmtMoney, fmtPreco, fmtQtd, mensagemErro, ROTULO_CATEGORIA as CATEGORIAS } from "@/lib/utils";
import type { CategoriaCusto, CompraInsumo, Insumo } from "@/lib/types";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { DataLancamento, hojeLocal } from "@/components/ui/data-lancamento";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { toast } from "@/components/ui/toast";

// Ração e pós-larvas têm custo próprio (manejo alimentar e povoamento): a API não as aceita como insumo
const CATEGORIAS_INSUMO = (Object.keys(CATEGORIAS) as CategoriaCusto[]).filter(
  (c) => c !== "RACAO" && c !== "POS_LARVAS"
);


// Mudar uma compra reprocessa o preço médio: ciclos já encerrados podem ter o lucro "definitivo" alterado
const avisoEncerrados = (n: number, acao: string) =>
  `${acao} pode recalcular o custo de ${n} ciclo${n > 1 ? "s" : ""} já encerrado${n > 1 ? "s" : ""}, ` +
  `mudando o lucro realizado mostrado como definitivo. Continuar?`;
const recalculadosTexto = (n?: number) =>
  n ? ` · ${n} ciclo${n > 1 ? "s" : ""} encerrado${n > 1 ? "s" : ""} recalculado${n > 1 ? "s" : ""}` : "";

const compraVazia = () => ({
  produto: "",
  unidade: "kg",
  categoria: "OUTROS" as CategoriaCusto,
  data: hojeLocal(),
  retroativo: false,
  quantidade: "",
  valor: "",
  fornecedor: "",
  observacao: "",
});

const UNIDADES = ["kg", "L", "saco", "unidade"];
const SELECT =
  "w-full mt-1 rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm font-semibold text-slate-800 focus:border-sky-500 focus:outline-none h-11";

const totalComprado = (lista: CompraInsumo[]) => lista.reduce((soma, c) => soma + c.quantidade, 0);

/** Situação em palavras simples; a ordem põe primeiro o que pede ação. */
function situacao(insumo: Insumo, comprado: number) {
  const saldo = insumo.saldo ?? 0;
  if (!insumo.ativo) return { ordem: 5, rotulo: "Inativo", badge: "secondary", barra: "bg-slate-300" } as const;
  if (saldo < 0) return { ordem: 0, rotulo: "Falta anotar uma compra", badge: "destructive", barra: "bg-red-500" } as const;
  if (comprado === 0) return { ordem: 1, rotulo: "Sem compras", badge: "warning", barra: "bg-amber-500" } as const;
  if (saldo === 0) return { ordem: 2, rotulo: "Acabou", badge: "warning", barra: "bg-amber-500" } as const;
  // shortcut: 20% de tudo que já foi comprado; trocar por estoque mínimo por produto quando a API tiver o campo
  if (saldo <= comprado * 0.2) return { ordem: 3, rotulo: "Acabando", badge: "warning", barra: "bg-amber-500" } as const;
  return { ordem: 4, rotulo: "Em estoque", badge: "success", barra: "bg-emerald-500" } as const;
}

export default function InsumosPage() {
  const [insumos, setInsumos] = useState<Insumo[]>([]);
  const [compras, setCompras] = useState<Record<string, CompraInsumo[]>>({});
  const [loading, setLoading] = useState(true);
  const [erro, setErro] = useState<string | null>(null);
  // Cada alteração incrementa a versão, e o efeito recarrega estoque e compras
  const [versao, setVersao] = useState(0);
  const recarregar = () => setVersao((v) => v + 1);

  const [form, setForm] = useState(compraVazia);
  const [editando, setEditando] = useState<{ insumo: Insumo; compra: CompraInsumo } | null>(null);
  const [aberto, setAberto] = useState<string | null>(null);
  const [salvando, setSalvando] = useState(false);
  const [excluindoId, setExcluindoId] = useState<string | null>(null);

  useEffect(() => {
    let ativo = true;
    async function carregar() {
      try {
        const lista = await insumosApi.listar();
        // shortcut: uma chamada por produto; se a lista crescer muito, a API deve devolver o total comprado
        const porInsumo = await Promise.all(
          lista.map(async (i) => [i.id, await insumosApi.compras.listar(i.id)] as const)
        );
        if (!ativo) return;
        setInsumos(lista);
        setCompras(Object.fromEntries(porInsumo));
        setErro(null);
      } catch (err) {
        if (ativo) setErro(mensagemErro(err, "Tente novamente"));
      } finally {
        if (ativo) setLoading(false);
      }
    }
    carregar();
    return () => {
      ativo = false;
    };
  }, [versao]);

  const nomeDigitado = form.produto.trim().toLocaleLowerCase("pt-BR");
  const existente = editando?.insumo ?? insumos.find((i) => i.nome.toLocaleLowerCase("pt-BR") === nomeDigitado);
  const unidade = existente?.unidade_uso ?? form.unidade;
  const quantidade = parseFloat(form.quantidade);
  const valor = parseFloat(form.valor);
  const locais = [...new Set(Object.values(compras).flat().flatMap((c) => (c.fornecedor ? [c.fornecedor] : [])))];

  const limpar = () => {
    setForm(compraVazia());
    setEditando(null);
  };

  const editar = (insumo: Insumo, compra: CompraInsumo) => {
    setEditando({ insumo, compra });
    setForm({
      ...compraVazia(),
      produto: insumo.nome,
      data: compra.data_compra,
      // Compra de dias atrás editada hoje já é retroativa, mesmo que na época não fosse
      retroativo: compra.retroativo || compra.data_compra < hojeLocal(),
      quantidade: String(compra.quantidade),
      valor: String(compra.valor_total_rs),
      fornecedor: compra.fornecedor ?? "",
      observacao: compra.observacao ?? "",
    });
    document.getElementById("adicionar-compra")?.scrollIntoView({ behavior: "smooth" });
  };

  const salvar = async (e: React.FormEvent) => {
    e.preventDefault();
    setSalvando(true);
    const payload = {
      data_compra: form.data,
      quantidade,
      valor_total_rs: valor,
      fornecedor: form.fornecedor.trim() || null,
      observacao: form.observacao.trim() || null,
      // A caixa marcada com a data de hoje não é retroativa de fato
      retroativo: form.retroativo && form.data < hojeLocal(),
    };
    try {
      if (editando) {
        const { insumo, compra } = editando;
        const inicio = payload.data_compra < compra.data_compra ? payload.data_compra : compra.data_compra;
        const { ciclos_encerrados } = await insumosApi.compras.impacto(insumo.id, compra.id, inicio);
        if (ciclos_encerrados > 0 && !window.confirm(avisoEncerrados(ciclos_encerrados, "Corrigir a compra"))) return;
        const salva = await insumosApi.compras.atualizar(insumo.id, compra.id, payload);
        toast.success(
          "Compra atualizada!",
          `${insumo.nome}: saldo e preço médio recalculados${recalculadosTexto(salva.ciclos_encerrados_recalculados)}`
        );
      } else {
        const insumo =
          existente ??
          (await insumosApi.criar({ nome: form.produto.trim(), unidade_uso: form.unidade, categoria: form.categoria }));
        await insumosApi.compras.criar(insumo.id, payload);
        toast.success("Compra salva!", `${fmtQtd(quantidade)} ${insumo.unidade_uso} de ${insumo.nome}`);
      }
      limpar();
    } catch (err) {
      toast.error("Erro ao salvar a compra", mensagemErro(err, "Tente novamente"));
    } finally {
      // Recarrega também no erro: o produto novo pode ter sido criado antes de a compra falhar
      recarregar();
      setSalvando(false);
    }
  };

  const excluirCompra = async (insumo: Insumo, compra: CompraInsumo) => {
    const resumo = `${fmtData(compra.data_compra)}, ${fmtQtd(compra.quantidade)} ${insumo.unidade_uso}, ${fmtMoney(compra.valor_total_rs)}`;
    setExcluindoId(compra.id);
    try {
      const { ciclos_encerrados } = await insumosApi.compras.impacto(insumo.id, compra.id);
      const aviso = ciclos_encerrados > 0 ? `\n\n${avisoEncerrados(ciclos_encerrados, "Excluir a compra")}` : "";
      if (!window.confirm(`Excluir a compra de ${resumo}? O preço médio e os usos já lançados serão recalculados.${aviso}`)) {
        return;
      }
      const { ciclos_encerrados_recalculados } = await insumosApi.compras.excluir(insumo.id, compra.id);
      toast.success("Compra excluída", `${resumo}${recalculadosTexto(ciclos_encerrados_recalculados)}`);
      if (editando?.compra.id === compra.id) limpar();
      recarregar();
    } catch (err) {
      toast.error("Erro ao excluir a compra", mensagemErro(err, "Tente novamente"));
    } finally {
      setExcluindoId(null);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center py-32">
        <Loader2 className="w-8 h-8 text-sky-500 animate-spin" />
      </div>
    );
  }

  const estoque = insumos
    .map((insumo) => {
      const lista = compras[insumo.id] ?? [];
      const comprado = totalComprado(lista);
      return { insumo, lista, comprado, ...situacao(insumo, comprado) };
    })
    .sort((a, b) => a.ordem - b.ordem);
  const atencao = estoque.filter((p) => p.ordem < 4).length;

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      <div className="pb-2 border-b border-slate-200">
        <span className="text-xs font-bold uppercase tracking-wider text-slate-400">Módulo Econômico</span>
        <h1 className="text-2xl sm:text-3xl font-black text-slate-900 tracking-tight">Insumos</h1>
        <p className="text-slate-500 text-xs mt-1">
          Anote aqui o que comprou. O uso é lançado na aba Insumos de cada viveiro.
        </p>
      </div>

      {erro ? (
        <Card>
          <CardContent className="py-10 text-center space-y-3">
            <p className="text-sm font-bold text-slate-900">Não foi possível carregar os insumos</p>
            <p className="text-xs text-slate-500">{erro}</p>
            <Button type="button" variant="outline" size="sm" onClick={recarregar}>
              Tentar novamente
            </Button>
          </CardContent>
        </Card>
      ) : (
        <>
          {/* ── Adicionar compra ── */}
          <Card id="adicionar-compra">
            <CardHeader className="pb-3">
              <CardTitle className="text-base flex items-center gap-2">
                <ShoppingCart className="w-4 h-4 text-sky-600" />
                {editando ? "Corrigir compra" : "Adicionar compra"}
              </CardTitle>
              <p className="text-xs text-slate-500 mt-1">Estoque que já existe também entra como uma compra.</p>
            </CardHeader>
            <CardContent className="pt-0">
              <form onSubmit={salvar} className="space-y-5">
                <fieldset className="space-y-3">
                  <legend className="text-sm font-bold text-slate-900 mb-2">1. Onde e quando</legend>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 items-start">
                    <div>
                      <Label htmlFor="compra-local">Local da compra</Label>
                      <Input
                        id="compra-local"
                        maxLength={120}
                        list="locais-de-compra"
                        value={form.fornecedor}
                        onChange={(e) => setForm({ ...form, fornecedor: e.target.value })}
                        placeholder="Ex: loja ou fornecedor"
                        className="mt-1"
                      />
                      <datalist id="locais-de-compra">
                        {locais.map((l) => (
                          <option key={l} value={l} />
                        ))}
                      </datalist>
                    </div>
                    <DataLancamento
                      label="Data da compra *"
                      value={form.data}
                      onChange={(data) => setForm((f) => ({ ...f, data }))}
                      retroativo={form.retroativo}
                      onRetroativoChange={(retroativo) => setForm((f) => ({ ...f, retroativo }))}
                    />
                  </div>
                </fieldset>

                <hr className="border-slate-100" />

                <fieldset className="space-y-3">
                  <legend className="text-sm font-bold text-slate-900 mb-2">2. O que comprou</legend>
                  <div>
                    <Label htmlFor="compra-produto">Produto *</Label>
                    <Input
                      id="compra-produto"
                      required
                      maxLength={120}
                      list="produtos-cadastrados"
                      autoComplete="off"
                      disabled={!!editando}
                      value={form.produto}
                      onChange={(e) => setForm({ ...form, produto: e.target.value })}
                      placeholder="Digite o nome do produto"
                      className="mt-1"
                    />
                    <datalist id="produtos-cadastrados">
                      {insumos.map((i) => (
                        <option key={i.id} value={i.nome} />
                      ))}
                    </datalist>
                    <p className="text-xs text-slate-500 mt-1" aria-live="polite">
                      {existente
                        ? `Já cadastrado. Saldo atual: ${fmtQtd(existente.saldo ?? 0)} ${existente.unidade_uso}.`
                        : nomeDigitado
                          ? "Produto novo: será cadastrado junto com a compra."
                          : ""}
                    </p>
                  </div>

                  {!existente && nomeDigitado && (
                    <div className="grid grid-cols-2 gap-3">
                      <div>
                        <Label htmlFor="insumo-unidade">Medido em *</Label>
                        <select
                          id="insumo-unidade"
                          value={form.unidade}
                          onChange={(e) => setForm({ ...form, unidade: e.target.value })}
                          className={SELECT}
                        >
                          {UNIDADES.map((u) => (
                            <option key={u} value={u}>
                              {u}
                            </option>
                          ))}
                        </select>
                      </div>
                      <div>
                        <Label htmlFor="insumo-categoria">Para que serve *</Label>
                        <select
                          id="insumo-categoria"
                          value={form.categoria}
                          onChange={(e) => setForm({ ...form, categoria: e.target.value as CategoriaCusto })}
                          className={SELECT}
                        >
                          {CATEGORIAS_INSUMO.map((c) => (
                            <option key={c} value={c}>
                              {CATEGORIAS[c]}
                            </option>
                          ))}
                        </select>
                      </div>
                    </div>
                  )}

                  <div className="grid grid-cols-2 gap-3">
                    <div>
                      <Label htmlFor="compra-quantidade">Quantidade ({unidade}) *</Label>
                      <Input
                        id="compra-quantidade"
                        required
                        type="number"
                        inputMode="decimal"
                        step="any"
                        min="0.0001"
                        max="9999999999"
                        value={form.quantidade}
                        onChange={(e) => setForm({ ...form, quantidade: e.target.value })}
                        className="mt-1"
                      />
                    </div>
                    <div>
                      <Label htmlFor="compra-valor">Valor total (R$) *</Label>
                      <Input
                        id="compra-valor"
                        required
                        type="number"
                        inputMode="decimal"
                        step="0.01"
                        min="0.01"
                        max="9999999999"
                        value={form.valor}
                        onChange={(e) => setForm({ ...form, valor: e.target.value })}
                        className="mt-1"
                      />
                    </div>
                  </div>
                  <p className="text-xs text-slate-500" aria-live="polite">
                    {quantidade > 0 && valor > 0 ? `Saiu por ${fmtPreco(valor / quantidade)} por ${unidade}` : ""}
                  </p>
                  <div>
                    <Label htmlFor="compra-observacao">Observação</Label>
                    <Input
                      id="compra-observacao"
                      maxLength={500}
                      value={form.observacao}
                      onChange={(e) => setForm({ ...form, observacao: e.target.value })}
                      className="mt-1"
                    />
                  </div>
                </fieldset>

                <div className="flex justify-end gap-2">
                  {editando && (
                    <Button type="button" variant="outline" onClick={limpar}>
                      Cancelar
                    </Button>
                  )}
                  <Button type="submit" disabled={salvando}>
                    {salvando && <Loader2 className="w-4 h-4 animate-spin" />}
                    {editando ? "Salvar correção" : "Salvar compra"}
                  </Button>
                </div>
              </form>
            </CardContent>
          </Card>

          {/* ── Estoque ── */}
          <section className="space-y-3">
            <div>
              <h2 className="text-lg font-black text-slate-900 flex items-center gap-2">
                <Package className="w-5 h-5 text-sky-600" /> Estoque
              </h2>
              <p className="text-xs text-slate-500">
                {estoque.length === 0
                  ? "Nenhum produto ainda. Anote a primeira compra acima."
                  : atencao
                    ? `${atencao} de ${estoque.length} produtos pedem atenção`
                    : "Tudo em dia"}
              </p>
            </div>

            {estoque.map(({ insumo, lista, comprado, rotulo, badge, barra }) => {
              const saldo = insumo.saldo ?? 0;
              const restante = Math.max(0, saldo);
              const percentual = comprado > 0 ? Math.min(100, Math.round((restante / comprado) * 100)) : 0;
              const expandido = aberto === insumo.id;
              return (
                <Card key={insumo.id}>
                  <CardContent className="p-4 space-y-2">
                    <div className="flex items-start justify-between gap-2">
                      <span className="min-w-0">
                        <span className="block font-bold text-sm text-slate-900 truncate">{insumo.nome}</span>
                        <span className="block text-xs text-slate-400">{CATEGORIAS[insumo.categoria]}</span>
                      </span>
                      <Badge variant={badge} className="shrink-0">
                        {rotulo}
                      </Badge>
                    </div>
                    <p className="text-xs text-slate-500">
                      <strong className="text-2xl font-black text-slate-900 tabular-nums">{fmtQtd(restante)}</strong>{" "}
                      {insumo.unidade_uso} restantes de {fmtQtd(comprado)} {insumo.unidade_uso} comprados
                    </p>
                    <div
                      role="img"
                      aria-label={`${percentual}% restante`}
                      className="h-2 rounded-full bg-slate-100 overflow-hidden"
                    >
                      <div className={cn("h-full rounded-full", barra)} style={{ width: `${percentual}%` }} />
                    </div>
                    {saldo < 0 && (
                      <p className="text-xs text-red-600">
                        Usou {fmtQtd(-saldo)} {insumo.unidade_uso} a mais do que foi comprado.
                      </p>
                    )}
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      aria-expanded={expandido}
                      onClick={() => setAberto(expandido ? null : insumo.id)}
                    >
                      {expandido ? "Ocultar compras" : "Ver compras"}
                    </Button>

                    {expandido &&
                      (lista.length === 0 ? (
                        <p className="text-xs text-slate-400">Nenhuma compra anotada.</p>
                      ) : (
                        <ul className="divide-y divide-slate-100">
                          {lista.map((c) => (
                            <li key={c.id} className="py-3 flex items-start justify-between gap-3 text-xs">
                              <div className="min-w-0 space-y-0.5">
                                <p className="font-semibold text-slate-800">
                                  {fmtData(c.data_compra)}
                                  {c.retroativo && (
                                    <Badge variant="warning" className="ml-2 align-middle">
                                      retroativo
                                    </Badge>
                                  )}
                                </p>
                                <p className="text-slate-600 tabular-nums">
                                  {fmtQtd(c.quantidade)} {insumo.unidade_uso} por {fmtMoney(c.valor_total_rs)} (
                                  {fmtPreco(c.valor_total_rs / c.quantidade)}/{insumo.unidade_uso})
                                </p>
                                {c.fornecedor && <p className="text-slate-500 truncate">Local: {c.fornecedor}</p>}
                                {c.observacao && <p className="text-slate-500">{c.observacao}</p>}
                              </div>
                              <div className="flex items-center gap-1 shrink-0">
                                {excluindoId === c.id ? (
                                  <Loader2 className="w-4 h-4 text-sky-500 animate-spin" />
                                ) : (
                                  <>
                                    <button
                                      type="button"
                                      onClick={() => editar(insumo, c)}
                                      className="p-1.5 rounded-lg text-slate-500 hover:bg-slate-100"
                                      aria-label="Editar compra"
                                    >
                                      <Pencil className="w-4 h-4" />
                                    </button>
                                    <button
                                      type="button"
                                      onClick={() => excluirCompra(insumo, c)}
                                      className="p-1.5 rounded-lg text-red-500 hover:bg-red-50"
                                      aria-label="Excluir compra"
                                    >
                                      <Trash2 className="w-4 h-4" />
                                    </button>
                                  </>
                                )}
                              </div>
                            </li>
                          ))}
                        </ul>
                      ))}
                  </CardContent>
                </Card>
              );
            })}
          </section>
        </>
      )}
    </div>
  );
}
