"use client";

import { carregarFusoDaFazenda } from "@/components/ui/data-lancamento";
import { useEffect } from "react";
import { useRouter, usePathname } from "next/navigation";
import Link from "next/link";
import { LogOut, Moon, Package } from "lucide-react";
import { clearToken } from "@/lib/api";
import { useSessao } from "@/lib/sessao";
import { toast } from "@/components/ui/toast";

const NAV_ITEMS = [
  { href: "/vigia/ronda", label: "Ronda Noturna", icon: Moon },
  { href: "/vigia/insumos", label: "Insumos", icon: Package },
];

export default function VigiaLayout({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const { montado, user: sessao } = useSessao();
  const user = sessao?.role === "VIGIA" || sessao?.role === "GESTOR" ? sessao : null;

  useEffect(() => {
    if (montado && !user) router.push("/login");
  }, [montado, user, router]);

  // "Hoje" dos formulários no fuso da fazenda, o mesmo das regras de data da API
  useEffect(() => {
    if (user) carregarFusoDaFazenda();
  }, [user]);

  const handleLogout = () => {
    clearToken();
    toast.info("Sessão do vigia encerrada", "Turno finalizado!");
    router.push("/login");
  };

  if (!user) return null;

  return (
    <div className="min-h-screen flex flex-col bg-[#f8fafc]">
      {/* Top bar em Dark Navy (#0c1427) com destaque âmbar para turno noturno */}
      <header className="sticky top-0 z-30 bg-[#0c1427] text-white shadow-md border-b border-slate-800">
        <div className="flex items-center justify-between px-4 py-3 max-w-2xl mx-auto">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-amber-500/20 border border-amber-500/30 flex items-center justify-center text-amber-400">
              <Moon className="w-5 h-5" />
            </div>
            <div>
              <h1 className="font-extrabold text-sm tracking-tight text-white">SAD Carcinicultura</h1>
              <span className="text-[11px] font-semibold text-amber-400 flex items-center gap-1">
                <span className="w-1.5 h-1.5 rounded-full bg-amber-400 animate-pulse" />
                Vigia Noturno • Ronda
              </span>
            </div>
          </div>

          <div className="flex items-center gap-3">
            {user.role === "GESTOR" && (
              <Link href="/gestor/dashboard" className="text-xs font-semibold text-amber-300 hover:text-white">
                Painel do gestor
              </Link>
            )}
            <div className="text-right hidden sm:block">
              <p className="text-xs font-bold text-white">{user.nome}</p>
              <p className="text-[10px] text-slate-400">Plantão O₂</p>
            </div>
            <button
              onClick={handleLogout}
              title="Sair do sistema"
              className="p-2 rounded-xl text-slate-400 hover:text-red-400 hover:bg-white/10 transition-colors"
            >
              <LogOut className="w-4 h-4" />
            </button>
          </div>
        </div>

        {/* Abas de navegação, no mesmo padrão do layout do campo */}
        <nav className="flex border-t border-slate-800 bg-[#0c1427]/80 backdrop-blur-sm">
          {NAV_ITEMS.map((item) => {
            const isActive = pathname === item.href;
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`flex-1 min-w-0 flex flex-col sm:flex-row items-center justify-center gap-1 sm:gap-2 px-1 py-2 sm:py-2.5 text-center text-[11px] leading-tight sm:text-xs font-bold transition-all border-b-2 ${
                  isActive
                    ? "border-amber-400 text-amber-300 bg-white/5"
                    : "border-transparent text-slate-400 hover:text-white"
                }`}
              >
                <item.icon className="w-4 h-4 shrink-0" />
                {item.label}
              </Link>
            );
          })}
        </nav>
      </header>

      {/* Content */}
      <main className="flex-1 p-4 max-w-2xl mx-auto w-full">
        {children}
      </main>
    </div>
  );
}
