"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import type { LucideIcon } from "lucide-react";
import { cn } from "@/lib/utils";

/** Barra fixa no rodapé das áreas de campo e vigia, ao alcance do polegar. */
export function NavegacaoInferior({
  itens,
  corAtiva,
}: {
  itens: { href: string; label: string; icon: LucideIcon }[];
  corAtiva: string;
}) {
  const pathname = usePathname();
  return (
    <nav
      aria-label="Navegação principal"
      className="fixed inset-x-0 bottom-0 z-30 border-t border-slate-800 bg-[#0c1427] pb-[env(safe-area-inset-bottom)]"
    >
      <div className="mx-auto flex max-w-2xl">
        {itens.map((item) => {
          const ativo = pathname === item.href;
          return (
            <Link
              key={item.href}
              href={item.href}
              aria-current={ativo ? "page" : undefined}
              className={cn(
                "flex min-w-0 flex-1 flex-col items-center gap-1 border-t-2 px-1 py-2.5 text-[11px] font-bold",
                ativo ? cn("bg-white/5", corAtiva) : "border-transparent text-slate-400 hover:text-white"
              )}
            >
              <item.icon className="h-5 w-5 shrink-0" />
              <span className="max-w-full truncate">{item.label}</span>
            </Link>
          );
        })}
      </div>
    </nav>
  );
}
