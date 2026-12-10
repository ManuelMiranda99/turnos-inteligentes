"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useActionState } from "react";

import { entrar, registrar, type EstadoFormulario } from "@/app/acciones";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

function Campo(props: {
  nombre: "correo" | "contrasena" | "nombre_organizacion";
  etiqueta: string;
  tipo?: string;
  autoComplete: string;
  ayuda?: string;
  estado: EstadoFormulario;
}) {
  const errores = props.estado.campos?.[props.nombre];
  const valor = props.nombre === "contrasena" ? undefined : props.estado.valores?.[props.nombre];
  return (
    <div className="space-y-1.5">
      <Label htmlFor={props.nombre}>{props.etiqueta}</Label>
      <Input
        id={props.nombre}
        name={props.nombre}
        type={props.tipo ?? "text"}
        autoComplete={props.autoComplete}
        defaultValue={valor}
        aria-invalid={errores ? true : undefined}
        aria-describedby={errores ? `${props.nombre}-error` : undefined}
        required
      />
      {errores ? (
        <p id={`${props.nombre}-error`} className="text-sm text-destructive">
          {errores.join(". ")}
        </p>
      ) : props.ayuda ? (
        <p className="text-xs text-muted-foreground">{props.ayuda}</p>
      ) : null}
    </div>
  );
}

export function FormularioCuenta({ modo }: { modo: "registro" | "entrar" }) {
  const [estado, accion, pendiente] = useActionState(modo === "registro" ? registrar : entrar, {});
  const siguiente = useSearchParams().get("siguiente") ?? "";

  return (
    <form action={accion} className="space-y-4" noValidate>
      {modo === "registro" && (
        <Campo nombre="nombre_organizacion" etiqueta="Organización" autoComplete="organization" estado={estado} />
      )}
      <Campo nombre="correo" etiqueta="Correo" tipo="email" autoComplete="email" estado={estado} />
      <Campo
        nombre="contrasena"
        etiqueta="Contraseña"
        tipo="password"
        autoComplete={modo === "registro" ? "new-password" : "current-password"}
        ayuda={modo === "registro" ? "Mínimo 10 caracteres." : undefined}
        estado={estado}
      />
      {modo === "entrar" && <input type="hidden" name="siguiente" value={siguiente} />}
      {estado.error && (
        <p role="alert" className="rounded-md border border-destructive/40 bg-destructive/5 px-3 py-2 text-sm text-destructive">
          {estado.error}
        </p>
      )}
      <Button type="submit" className="w-full" disabled={pendiente}>
        {pendiente ? "Un momento…" : modo === "registro" ? "Crear cuenta" : "Entrar"}
      </Button>
      <p className="text-center text-sm text-muted-foreground">
        {modo === "registro" ? (
          <>¿Ya tienes cuenta? <Link href="/entrar" className="underline">Entrar</Link></>
        ) : (
          <>¿No tienes cuenta? <Link href="/registro" className="underline">Crear una</Link></>
        )}
      </p>
    </form>
  );
}
