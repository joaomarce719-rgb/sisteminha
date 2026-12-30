import * as React from "react";

/** Cabeçalho padrão das páginas: título, uma frase de apoio e as ações. */
export function PageHeader({
  titulo,
  descricao,
  children,
}: {
  titulo: string;
  descricao?: React.ReactNode;
  children?: React.ReactNode;
}) {
  return (
    <div className="flex flex-col gap-3 pb-3 border-b border-slate-200/80 sm:flex-row sm:items-center sm:justify-between">
      <div className="min-w-0">
        <h1 className="text-xl sm:text-2xl font-extrabold tracking-tight text-slate-900">{titulo}</h1>
        {descricao && <p className="mt-0.5 text-xs sm:text-sm text-slate-500">{descricao}</p>}
      </div>
      {children && <div className="flex flex-wrap items-center gap-2 [&>*]:grow sm:[&>*]:grow-0">{children}</div>}
    </div>
  );
}
