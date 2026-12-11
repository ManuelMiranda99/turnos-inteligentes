import Link from "next/link";
import { redirect } from "next/navigation";
import { Suspense } from "react";

import { BotonBorrarCuenta, BotonBorrarEmpresa } from "@/components/boton-borrar-empresa";
import { buttonVariants } from "@/components/ui/button";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { api } from "@/lib/api";

const fecha = new Intl.DateTimeFormat("es-GT", { dateStyle: "medium", timeZone: "America/Guatemala" });

async function ListaEmpresas() {
  const { data, response } = await (await api()).GET("/empresas");
  if (response.status === 401) redirect("/salir");            // sesión vencida
  const propias = (data ?? []).filter((e) => !e.publica);
  const demo = (data ?? []).find((e) => e.publica);

  return (
    <div className="space-y-6">
      {propias.length === 0 ? (
        <div className="rounded-lg border border-dashed p-8 text-center">
          <p className="font-medium">Todavía no tienes empresas.</p>
          <p className="mt-1 text-sm text-muted-foreground">
            Crea la primera: ubica la sede, carga la planilla y listo.
          </p>
          <Link href="/empresas/nueva" className={`${buttonVariants()} mt-4`}>
            Nueva empresa
          </Link>
        </div>
      ) : (
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Sede</TableHead>
              <TableHead className="text-right">Trabajadores</TableHead>
              <TableHead>Creada</TableHead>
              <TableHead className="w-0" />
            </TableRow>
          </TableHeader>
          <TableBody>
            {propias.map((e) => (
              <TableRow key={e.id}>
                <TableCell>
                  <Link href={`/empresas/${e.id}`} className="font-medium underline-offset-4 hover:underline">
                    {e.nombre}
                  </Link>
                </TableCell>
                <TableCell className="text-right tabular-nums">{e.n_trabajadores}</TableCell>
                <TableCell className="text-muted-foreground">
                  {e.creado_en ? fecha.format(new Date(e.creado_en)) : "—"}
                </TableCell>
                <TableCell>
                  <BotonBorrarEmpresa id={e.id} nombre={e.nombre} />
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      )}
      {demo && (
        <p className="text-sm text-muted-foreground">
          ¿Quieres ver cómo se ve con datos? Mira la{" "}
          <Link href={`/empresas/${demo.id}`} className="underline">
            empresa de demostración
          </Link>{" "}
          ({demo.n_trabajadores} trabajadores, solo lectura).
        </p>
      )}
      <div className="border-t pt-4">
        <BotonBorrarCuenta />
      </div>
    </div>
  );
}

export default function MisEmpresas() {
  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between gap-4">
        <h1 className="font-heading text-2xl font-semibold tracking-tight">Mis empresas</h1>
        <Link href="/empresas/nueva" className={buttonVariants()}>
          Nueva empresa
        </Link>
      </div>
      <Suspense fallback={<p className="text-sm text-muted-foreground">Cargando…</p>}>
        <ListaEmpresas />
      </Suspense>
    </div>
  );
}
