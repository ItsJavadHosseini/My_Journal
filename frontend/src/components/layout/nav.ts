import {
  Activity,
  BarChart3,
  Building2,
  ClipboardList,
  Database,
  LayoutDashboard,
  ListOrdered,
  NotebookPen,
  Settings,
  ShieldCheck,
  Tags,
  type LucideIcon,
} from 'lucide-react';

export interface NavItem {
  to: string;
  label: string;
  icon: LucideIcon;
  /** Only match the exact path (used for the dashboard index route). */
  end?: boolean;
}

export interface NavSection {
  title?: string;
  items: NavItem[];
}

export const NAV_SECTIONS: NavSection[] = [
  {
    items: [
      { to: '/', label: 'Dashboard', icon: LayoutDashboard, end: true },
      { to: '/trades', label: 'Trades', icon: ListOrdered },
      { to: '/accounts', label: 'Accounts', icon: Building2 },
      { to: '/analytics', label: 'Analytics', icon: BarChart3 },
    ],
  },
  {
    title: 'Planning',
    items: [
      { to: '/journal', label: 'Journal', icon: NotebookPen },
      { to: '/trading-plans', label: 'Trading Plans', icon: ClipboardList },
      { to: '/risk', label: 'Risk Check', icon: ShieldCheck },
      { to: '/tags', label: 'Tags', icon: Tags },
    ],
  },
  {
    title: 'Data',
    items: [
      { to: '/data', label: 'Import / Export', icon: Database },
      { to: '/settings', label: 'Settings', icon: Settings },
    ],
  },
];

export const BRAND_ICON = Activity;
