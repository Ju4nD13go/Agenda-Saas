import { ChartColumn } from 'lucide-react'

import EmptyState from '@/components/EmptyState'
import PageHeader from '@/components/PageHeader'

// Its design PR (8) brings the numbers; for now it says what is coming
export default function ReportsPage() {
  return (
    <>
      <PageHeader title="Reportes" description="Cómo le va a tu negocio." />
      <EmptyState icon={ChartColumn} title="Aquí vas a ver tus ingresos y tus citas">
        Muy pronto: cuánto ganas en la semana y en el mes, también por profesional.
      </EmptyState>
    </>
  )
}
