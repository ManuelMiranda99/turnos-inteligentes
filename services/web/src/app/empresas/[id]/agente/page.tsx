import { notFound } from "next/navigation";
import { Suspense } from "react";

import { ChatAgente } from "@/components/agente/chat-agente";
import { api } from "@/lib/api";
import { PREGUNTAS_EJEMPLO } from "@/lib/agente/ejemplos";

async function Agente({ params }: { params: Promise<{ id: string }> }) {
  const id = Number((await params).id);
  if (!Number.isInteger(id)) notFound();
  const { data: empresa } = await (await api()).GET("/empresas/{empresa_id}", { params: { path: { empresa_id: id } } });
  if (!empresa) notFound();
  return <ChatAgente empresaId={id} ejemplos={PREGUNTAS_EJEMPLO} esDemo={empresa.publica} />;
}

export default function PaginaAgente({ params }: PageProps<"/empresas/[id]/agente">) {
  return (
    <Suspense fallback={<div className="h-64 animate-pulse rounded-xl border bg-muted" />}>
      <Agente params={params} />
    </Suspense>
  );
}
