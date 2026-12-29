"use client";

import { carregarFusoDaFazenda } from "@/components/ui/data-lancamento";
import { useEffect, useState } from "react";
import { useRouter, usePathname } from "next/navigation";
import Link from "next/link";
import {
  Shell,
  LayoutDashboard,
  DollarSign,
  Users,
  Moon,
  LogOut,
  Menu,
  X,
  ChevronRight,
  TrendingUp,
  Shield,
  ShieldCheck,
  Utensils,
  Package,
  Activity,
  ClipboardList,
} from "lucide-react";
import { clearToken, isSuperadmin } from "@/lib/api";
import { useSessao } from "@/lib/sessao";

const NAV_GRUPOS = [
  {
    titulo: "Produção",
    itens: [
      { href: "/gestor/dashboard", label: "Dashboard", icon: LayoutDashboard },
      { href: "/gestor/viveiros", label: "Viveiros & Ciclos", icon: Shell },
      { href: "/gestor/simulacao", label: "Simulador ΔV", icon: TrendingUp },
    ],
  },
  {
    titulo: "Gestão",
    itens: [
      { href: "/gestor/financeiro", label: "Financeiro", icon: DollarSign },
      { href: "/gestor/insumos", label: "Insumos", icon: Package },
      { href: "/gestor/tabelas-alimentares", label: "Tabelas Alimentares", icon: Utensils },
    ],
  },
  {
    titulo: "Operação",
    itens: [
      { href: "/campo/hoje", label: "Registro de Campo", icon: ClipboardList },
      { href: "/vigia/ronda", label: "Ronda Noturna", icon: Moon },
      { href: "/gestor/painel-noturno", label: "Painel Noturno", icon: Activity },
    ],
  },
  {
    titulo: "Administração",
    itens: [
      { href: "/gestor/usuarios", label: "Equipe", icon: Users },
      { href: "/gestor/auditoria", label: "Auditoria", icon: ShieldCheck },
      { href: "/admin", label: "Painel Superadmin", icon: Shield },
    ],
  },
];

export default function GestorLayout({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const { montado, user: sessao } = useSessao();
  const user = sessao?.role === "GESTOR" ? sessao : null;
  const [sidebarOpen, setSidebarOpen] = useState(false);

  useEffect(() => {
    if (montado && !user) router.push("/login");
  }, [montado, user, router]);

  // "Hoje" dos formulários no fuso da fazenda, o mesmo das regras de data da API
  useEffect(() => {
    if (user) carregarFusoDaFazenda();
  }, [user]);

  const handleLogout = () => {
    clearToken();
    router.push("/login");
  };

  if (!user) return null;

  return (
    <div className="min-h-screen flex">
      {/* Sidebar overlay (mobile) */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 bg-black/60 z-40 lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Sidebar */}
      <aside
        className={`fixed lg:sticky top-0 left-0 z-50 h-dvh w-72 max-w-[85vw] bg-[#0c1427] border-r border-slate-800/80 flex flex-col transition-transform duration-300 lg:translate-x-0 ${
          sidebarOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        {/* Logo */}
        <div className="px-5 py-4 flex items-center gap-3 border-b border-slate-800">
          <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-ocean-500 to-sky-400 flex items-center justify-center shadow-lg shadow-ocean-500/20">
            <Shell className="w-5 h-5 text-white" />
          </div>
          <div>
            <h2 className="font-bold text-base text-white">SAD Carcinicultura</h2>
            <span className="text-xs text-sky-400 font-semibold uppercase tracking-wider">Gestor</span>
          </div>
          <button
            onClick={() => setSidebarOpen(false)}
            aria-label="Fechar menu"
            className="ml-auto lg:hidden p-2 text-slate-400 hover:text-white"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Nav */}
        <nav className="flex-1 p-3 space-y-3 overflow-y-auto">
          {NAV_GRUPOS.map((grupo) => (
            <div key={grupo.titulo}>
              <p className="px-4 pb-1 text-[10px] font-bold uppercase tracking-widest text-slate-500">
                {grupo.titulo}
              </p>
              {grupo.itens
                .filter((item) => item.href !== "/admin" || isSuperadmin(user))
                .map((item) => {
                  const isActive = pathname === item.href;
                  return (
                    <Link
                      key={item.href}
                      href={item.href}
                      onClick={() => setSidebarOpen(false)}
                      className={`flex items-center gap-3 px-4 py-2.5 lg:py-2 rounded-xl text-sm font-semibold transition-all ${
                        isActive
                          ? "bg-sky-500/15 text-sky-400"
                          : "text-slate-400 hover:bg-white/5 hover:text-slate-100"
                      }`}
                    >
                      <item.icon className="w-4 h-4 shrink-0" />
                      {item.label}
                      {isActive && <ChevronRight className="w-4 h-4 ml-auto text-sky-400" />}
                    </Link>
                  );
                })}
            </div>
          ))}
        </nav>

        {/* User */}
        <div className="p-4 border-t border-slate-800">
          <div className="flex items-center gap-3 px-3 mb-3">
            <div className="w-9 h-9 rounded-full bg-gradient-to-br from-sky-600 to-emerald-500 flex items-center justify-center text-white font-bold text-sm">
              {user.nome.charAt(0).toUpperCase()}
            </div>
            <div className="flex-1 min-w-0">
              <p className="text-sm font-bold text-white truncate">
                {user.nome}
              </p>
              <p className="text-xs text-sky-400">Gestor / Dono</p>
            </div>
          </div>
          <button
            onClick={handleLogout}
            className="flex items-center gap-2 w-full px-4 py-2.5 rounded-xl text-sm text-slate-400 hover:text-red-400 hover:bg-red-500/10 transition-all font-semibold"
          >
            <LogOut className="w-4 h-4" />
            Sair
          </button>
        </div>
      </aside>

      {/* Main Content Area com fundo limpo enterprise */}
      <main className="flex-1 min-w-0 bg-[#f8fafc]">
        {/* Top bar (mobile) */}
        <div className="lg:hidden sticky top-0 z-30 flex items-center gap-2 px-3 py-2 bg-white/95 backdrop-blur-lg border-b border-slate-200">
          <button
            onClick={() => setSidebarOpen(true)}
            aria-label="Abrir menu"
            className="p-2.5 rounded-xl hover:bg-slate-100"
          >
            <Menu className="w-5 h-5 text-slate-700" />
          </button>
          <h1 className="font-bold text-slate-900">SAD Carcinicultura</h1>
        </div>

        <div className="p-4 sm:p-6 lg:p-8">{children}</div>
      </main>
    </div>
  );
}
