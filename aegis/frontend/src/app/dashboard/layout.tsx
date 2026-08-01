import { AuthGuard } from "@/components/auth/auth-guard";
import { Sidebar } from "@/components/layout/sidebar";
import { Topbar } from "@/components/layout/topbar";

export default function DashboardLayout({ children }: { children: React.ReactNode }) {
  return (
    <AuthGuard>
      <div className="min-h-screen bg-void bg-grid-overlay">
        <Sidebar />
        <div className="md:pl-[240px]">
          <Topbar />
          <main className="mx-auto max-w-[1400px] p-6">{children}</main>
        </div>
      </div>
    </AuthGuard>
  );
}
