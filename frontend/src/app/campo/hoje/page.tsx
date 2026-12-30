"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle, CheckCircle2, ChevronRight, Loader2, Package, Scale, Sprout, Utensils,
} from "lucide-react";
import { alertasApi, biometriasApi, ciclosApi, manejosApi, viveirosApi } from "@/lib/api";
import { useSessao } from "@/lib/sessao";
import { hojeLocal } from "@/components/ui/data-lancamento";
import { LIMITE_BIOMETRIA_DIAS, diasDesde, ultimaData } from "@/lib/pendencias";
import { cn, mensagemErro } from "@/lib/utils";
import type { Alerta, CicloProdutivo } from "@/lib/types";

interface Tarefa {
  chave: string;
  href: string;
  titulo: string;
  detalhe: string;
  feita: boolean;
  /** Sem check verde: a tarefa sai das pendentes, mas pode faltar mais um lançamento no dia. */
  semCheck?: boolean;
  icon: typeof Utensils;
}

const ATALHOS = [
  { href: "/campo/manejo", label: "Lançar ração", icon: Utensils, cor: "bg-emerald-50 text-emerald-700" },
  { href: "/campo/biometria", label: "Biometria", icon: Scale, cor: "bg-sky-50 text-sky-700" },
  { href: "/campo/insumos", label: "Usar insumo", icon: Package, cor: "bg-amber-50 text-amber-700" },
  { href: "/campo/preparo", label: "Preparo", icon: Sprout, cor: "bg-slate-100 text-slate-700" },
];

export default function HojePage() {
  const { user } = useSessao();
  const ehGestor = user?.role === "GESTOR";
  const [tarefas, setTarefas] = useState<Tarefa[] | null>(null);
  const [alertas, setAlertas] = useState<Alerta[]>([]);
  const [erro, setErro] = useState("");

  useEffect(() => {
    async function carregar() {
      try {
        const [viveiros, ativos, planejados] = await Promise.all([
          viveirosApi.listar(),
          ciclosApi.listar({ status_filtro: "ATIVO" }),
          ciclosApi.listar({ status_filtro: "PLANEJADO" }),
        ]);
        const nome = (c: CicloProdutivo) =>
          viveiros.find((v) => v.id === c.viveiro_id)?.identificacao ?? "Viveiro";
        const hoje = hojeLocal();

        const porCiclo = await Promise.all(
          ativos.map(async (c) => {
            // Sem resposta não há como saber: a tela mostra erro em vez de dizer "feito"
            const [manejos, biometrias] = await Promise.all([
              manejosApi.listar(c.id),
              biometriasApi.listar(c.id),
            ]);
            const tratos = manejos.filter((m) => m.data_registro.slice(0, 10) === hoje).length;
            const lista: Tarefa[] = [
              {
                chave: `m-${c.id}`,
                href: `/campo/manejo?ciclo=${c.id}`,
                titulo: `Ração · ${nome(c)}`,
                detalhe:
                  tratos === 0 ? "Nenhum lançamento hoje" : `${tratos} lançamento${tratos > 1 ? "s" : ""} hoje`,
                feita: tratos > 0,
                semCheck: true,
                icon: Utensils,
              },
            ];
            const ultima = ultimaData(biometrias.map((b) => b.data_medicao));
            const dias = diasDesde(ultima ?? c.data_povoamento, hoje);
            if (dias > LIMITE_BIOMETRIA_DIAS) {
              lista.push({
                chave: `b-${c.id}`,
                href: `/campo/biometria?ciclo=${c.id}`,
                titulo: `Biometria · ${nome(c)}`,
                detalhe: ultima ? `Última há ${dias} dias` : `Nenhuma em ${dias} dias de cultivo`,
                feita: false,
                icon: Scale,
              });
            }
            return lista;
          })
        );

        setTarefas([
          ...porCiclo.flat(),
          ...planejados.map((c) => ({
            chave: `p-${c.id}`,
            href: `/campo/preparo?ciclo=${c.id}`,
            titulo: `Preparo · ${nome(c)}`,
            detalhe: `Povoamento previsto para ${c.data_povoamento.split("-").reverse().join("/")}`,
            feita: false,
            icon: Sprout,
          })),
        ]);
      } catch (err) {
        setErro(mensagemErro(err, "Não foi possível carregar as tarefas."));
      }
    }
    carregar();
  }, []);

  // A API só entrega alertas ao vigia e ao gestor
  useEffect(() => {
    if (!ehGestor) return;
    alertasApi.listar({ status_alerta: "ABERTO" }).then(setAlertas).catch(() => {});
  }, [ehGestor]);

  const pendentes = tarefas?.filter((t) => !t.feita).length ?? 0;
  const ordenadas = tarefas && [...tarefas].sort((a, b) => Number(a.feita) - Number(b.feita));

  return (
    <div className="max-w-xl mx-auto space-y-5">
      <div className="rounded-2xl bg-gradient-to-br from-[#0c1527] to-[#152238] p-4 text-white">
        <h1 className="text-xl font-black">Olá, {user?.nome.split(" ")[0]}</h1>
        <p className="text-xs text-slate-300 first-letter:uppercase">
          {new Date().toLocaleDateString("pt-BR", { weekday: "long", day: "numeric", month: "long" })}
          {tarefas && ` · ${pendentes === 0 ? "nada pendente" : `${pendentes} pendente${pendentes > 1 ? "s" : ""}`}`}
        </p>
      </div>

      {alertas.length > 0 && (
        <Link href="/gestor/painel-noturno" className="block rounded-2xl border border-red-200 bg-red-50 p-4">
          <p className="flex items-center gap-2 text-sm font-bold text-red-700">
            <AlertTriangle className="h-4 w-4" /> {alertas.length} alerta{alertas.length > 1 ? "s" : ""} em aberto
          </p>
          <ul className="mt-1 text-xs text-red-700">
            {alertas.slice(0, 3).map((a) => (
              <li key={a.id}>{a.viveiro_identificacao}: {a.titulo}</li>
            ))}
          </ul>
        </Link>
      )}

      <div className="grid grid-cols-2 gap-3">
        {ATALHOS.map((a) => (
          <Link
            key={a.href}
            href={a.href}
            className="flex items-center gap-3 rounded-2xl border border-slate-200 bg-white p-3 shadow-sm active:scale-95"
          >
            <span className={cn("flex h-10 w-10 shrink-0 items-center justify-center rounded-xl", a.cor)}>
              <a.icon className="h-5 w-5" />
            </span>
            <span className="text-sm font-bold text-slate-800">{a.label}</span>
          </Link>
        ))}
      </div>

      <section>
        <h2 className="mb-2 text-xs font-bold uppercase tracking-wider text-slate-500">Tarefas de hoje</h2>
        {erro ? (
          <p className="rounded-2xl border border-red-200 bg-red-50 p-4 text-xs text-red-700">{erro}</p>
        ) : !ordenadas ? (
          <div className="flex justify-center py-8">
            <Loader2 className="h-6 w-6 animate-spin text-emerald-500" />
          </div>
        ) : ordenadas.length === 0 ? (
          <p className="rounded-2xl border border-slate-200 bg-white p-4 text-center text-xs text-slate-500">
            Nenhum viveiro em cultivo ou em preparo.
          </p>
        ) : (
          <ul className="divide-y divide-slate-100 overflow-hidden rounded-2xl border border-slate-200 bg-white">
            {ordenadas.map((t) => (
              <li key={t.chave}>
                <Link href={t.href} className="flex items-center gap-3 p-4">
                  {t.feita && !t.semCheck ? (
                    <CheckCircle2 className="h-5 w-5 shrink-0 text-emerald-600" />
                  ) : (
                    <t.icon className={cn("h-5 w-5 shrink-0", t.feita ? "text-slate-400" : "text-amber-600")} />
                  )}
                  <span className="min-w-0 flex-1">
                    <span className="block text-sm font-bold text-slate-900">{t.titulo}</span>
                    <span className="block text-xs text-slate-500">{t.detalhe}</span>
                  </span>
                  <ChevronRight className="h-4 w-4 shrink-0 text-slate-400" />
                </Link>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
