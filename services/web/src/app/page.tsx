import Link from "next/link";

import { buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

const PASOS = [
  {
    titulo: "1. Ubica tu sede",
    texto: "Marca en el mapa dónde trabaja tu equipo o elige una sede de prueba.",
  },
  {
    titulo: "2. Carga tu planilla",
    texto: "Un CSV con código, zona de residencia, salario y hora de entrada. Sin nombres ni direcciones.",
  },
  {
    titulo: "3. Mide y decide",
    texto: "Horas perdidas en el tráfico, su costo en quetzales y horarios escalonados o teletrabajo que lo reducen.",
  },
];

export default function Inicio() {
  return (
    <div className="space-y-12">
      <section className="space-y-5 pt-6">
        <h1 className="font-heading max-w-3xl text-4xl font-semibold tracking-tight text-balance">
          ¿Cuánto le cuesta el tráfico de la Ciudad de Guatemala a tu planilla?
        </h1>
        <p className="max-w-2xl text-lg text-muted-foreground text-pretty">
          Turnos Inteligentes estima las horas que tu equipo pierde en los corredores más congestionados y
          propone horarios de entrada escalonados o días de teletrabajo que las devuelven, sin que nadie empeore.
        </p>
        <div className="flex flex-wrap gap-3">
          <a href="/demo" className={buttonVariants({ size: "lg" })}>
            Ver la demo
          </a>
          <Link href="/registro" className={buttonVariants({ variant: "outline", size: "lg" })}>
            Crear cuenta
          </Link>
        </div>
      </section>
      <section className="grid gap-4 sm:grid-cols-3">
        {PASOS.map((p) => (
          <Card key={p.titulo}>
            <CardHeader>
              <CardTitle>{p.titulo}</CardTitle>
              <CardDescription>{p.texto}</CardDescription>
            </CardHeader>
            <CardContent />
          </Card>
        ))}
      </section>
    </div>
  );
}
