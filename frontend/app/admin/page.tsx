import { redirect } from 'next/navigation'
import { auth } from '@/auth'
import { AdminPage } from '@/components/admin-page'

export default async function Page() {
  const session = await auth()
  if (session?.user?.role !== 'admin') redirect('/login?callbackUrl=%2Fadmin')

  return <AdminPage isAdmin />
}
