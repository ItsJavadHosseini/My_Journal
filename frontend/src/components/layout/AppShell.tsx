import { useEffect, useState } from 'react';
import { NavLink, Outlet, useLocation } from 'react-router-dom';
import * as DialogPrimitive from '@radix-ui/react-dialog';
import { Menu, PanelLeftClose, PanelLeftOpen, X } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { cn } from '@/lib/cn';
import { BRAND_ICON, NAV_SECTIONS } from '@/components/layout/nav';
import { AccountSelector } from '@/components/layout/AccountSelector';
import { HealthIndicator } from '@/components/layout/HealthIndicator';
import { ThemeToggle } from '@/components/layout/ThemeToggle';
import { SettingsMenu } from '@/components/layout/SettingsMenu';

const SIDEBAR_KEY = 'tj.sidebar';
const BrandIcon = BRAND_ICON;

function readCollapsed(): boolean {
  try {
    return window.localStorage.getItem(SIDEBAR_KEY) === 'collapsed';
  } catch {
    return false;
  }
}

function SidebarNav({ collapsed = false, onNavigate }: { collapsed?: boolean; onNavigate?: () => void }) {
  return (
    <nav aria-label="Main navigation" className="flex flex-1 flex-col gap-4 overflow-y-auto px-2 py-3">
      {NAV_SECTIONS.map((section, index) => (
        <div key={section.title ?? `section-${index}`} className="flex flex-col gap-0.5">
          {section.title && !collapsed ? (
            <p className="px-2.5 pt-1 pb-1 text-[10px] font-semibold tracking-wider text-muted-fg uppercase">
              {section.title}
            </p>
          ) : null}
          {section.items.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              onClick={onNavigate}
              title={collapsed ? item.label : undefined}
              className={({ isActive }) =>
                cn(
                  'flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-sm transition-colors',
                  collapsed && 'justify-center px-0',
                  isActive
                    ? 'bg-primary-soft font-medium text-primary'
                    : 'text-muted-fg hover:bg-hover hover:text-fg',
                )
              }
            >
              <item.icon className="h-4 w-4 shrink-0" aria-hidden="true" />
              {collapsed ? (
                <span className="sr-only">{item.label}</span>
              ) : (
                <span className="truncate">{item.label}</span>
              )}
            </NavLink>
          ))}
        </div>
      ))}
    </nav>
  );
}

function Brand({ collapsed = false }: { collapsed?: boolean }) {
  return (
    <div
      className={cn(
        'flex h-14 shrink-0 items-center gap-2 border-b border-line px-4',
        collapsed && 'justify-center px-0',
      )}
    >
      <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-primary text-white">
        <BrandIcon className="h-4 w-4" aria-hidden="true" />
      </span>
      {collapsed ? (
        <span className="sr-only">Trading Journal</span>
      ) : (
        <span className="truncate text-sm font-semibold tracking-tight text-fg">Trading Journal</span>
      )}
    </div>
  );
}

export function AppShell() {
  const [collapsed, setCollapsed] = useState(readCollapsed);
  const [mobileOpen, setMobileOpen] = useState(false);
  const location = useLocation();

  useEffect(() => {
    setMobileOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    try {
      window.localStorage.setItem(SIDEBAR_KEY, collapsed ? 'collapsed' : 'expanded');
    } catch {
      // ignore storage errors
    }
  }, [collapsed]);

  return (
    <div className="min-h-screen bg-background">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:rounded-md focus:bg-primary focus:px-3 focus:py-2 focus:text-sm focus:text-white"
      >
        Skip to content
      </a>

      {/* Desktop sidebar */}
      <aside
        className={cn(
          'fixed inset-y-0 left-0 z-30 hidden flex-col border-r border-line bg-surface lg:flex',
          collapsed ? 'w-[4.25rem]' : 'w-64',
        )}
      >
        <Brand collapsed={collapsed} />
        <SidebarNav collapsed={collapsed} />
        <div className="border-t border-line p-2">
          <Button
            variant="ghost"
            size="sm"
            className={cn('w-full', collapsed ? 'px-0' : 'justify-start')}
            onClick={() => setCollapsed((value) => !value)}
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            aria-expanded={!collapsed}
          >
            {collapsed ? (
              <PanelLeftOpen className="h-4 w-4" aria-hidden="true" />
            ) : (
              <>
                <PanelLeftClose className="h-4 w-4" aria-hidden="true" />
                Collapse
              </>
            )}
          </Button>
        </div>
      </aside>

      {/* Mobile drawer */}
      <DialogPrimitive.Root open={mobileOpen} onOpenChange={setMobileOpen}>
        <DialogPrimitive.Portal>
          <DialogPrimitive.Overlay className="fixed inset-0 z-40 bg-[var(--overlay)] animate-fade-in lg:hidden" />
          <DialogPrimitive.Content className="fixed inset-y-0 left-0 z-50 flex w-72 max-w-[85vw] flex-col border-r border-line bg-surface shadow-xl animate-slide-in focus:outline-none lg:hidden">
            <DialogPrimitive.Title className="sr-only">Navigation menu</DialogPrimitive.Title>
            <DialogPrimitive.Description className="sr-only">
              Move between pages of the trading journal.
            </DialogPrimitive.Description>
            <div className="flex items-center justify-between pr-2">
              <div className="flex-1">
                <Brand />
              </div>
              <DialogPrimitive.Close
                className="rounded-md p-1.5 text-muted-fg transition-colors hover:bg-hover hover:text-fg"
                aria-label="Close menu"
              >
                <X className="h-4 w-4" aria-hidden="true" />
              </DialogPrimitive.Close>
            </div>
            <SidebarNav onNavigate={() => setMobileOpen(false)} />
          </DialogPrimitive.Content>
        </DialogPrimitive.Portal>
      </DialogPrimitive.Root>

      <div
        className={cn(
          'flex min-h-screen flex-col transition-[padding] duration-150',
          collapsed ? 'lg:pl-[4.25rem]' : 'lg:pl-64',
        )}
      >
        <header className="sticky top-0 z-20 flex h-14 items-center gap-2 border-b border-line bg-surface/95 px-3 backdrop-blur sm:px-4">
          <Button
            variant="ghost"
            size="icon"
            className="lg:hidden"
            onClick={() => setMobileOpen(true)}
            aria-label="Open navigation menu"
          >
            <Menu className="h-5 w-5" aria-hidden="true" />
          </Button>
          <span className="mr-auto flex items-center gap-2 lg:hidden">
            <span className="flex h-6 w-6 items-center justify-center rounded-md bg-primary text-white">
              <BrandIcon className="h-3.5 w-3.5" aria-hidden="true" />
            </span>
            <span className="text-sm font-semibold text-fg">Trading Journal</span>
          </span>
          <div className="hidden flex-1 lg:block" />

          <AccountSelector />
          <HealthIndicator />
          <ThemeToggle />
          <SettingsMenu />
        </header>

        <main id="main-content" className="mx-auto w-full max-w-[1600px] flex-1 px-3 py-5 sm:px-5 lg:px-7">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
