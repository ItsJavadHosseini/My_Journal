import { CalendarDays } from 'lucide-react';
import { Input, Select } from '@/components/ui/input';
import { cn } from '@/lib/cn';
import type { DateRangeValue, RangePreset } from '@/lib/dates';

export interface DateRangeFilterProps {
  value: DateRangeValue;
  onChange: (value: DateRangeValue) => void;
  className?: string;
}

const PRESETS: Array<{ value: RangePreset; label: string }> = [
  { value: 'all', label: 'All time' },
  { value: '30d', label: 'Last 30 days' },
  { value: '90d', label: 'Last 90 days' },
  { value: 'ytd', label: 'Year to date' },
  { value: 'custom', label: 'Custom range' },
];

export function DateRangeFilter({ value, onChange, className }: DateRangeFilterProps) {
  const invalid = Boolean(
    value.preset === 'custom' && value.startDate && value.endDate && value.startDate >= value.endDate,
  );

  return (
    <div className={cn('flex flex-wrap items-end gap-2', className)}>
      <div className="flex flex-col gap-1">
        <label htmlFor="date-range-preset" className="text-[11px] font-medium text-muted-fg">
          Date range
        </label>
        <div className="flex items-center gap-2">
          <CalendarDays className="h-4 w-4 text-muted-fg" aria-hidden="true" />
          <Select
            id="date-range-preset"
            value={value.preset}
            onChange={(event) => {
              const preset = event.target.value as RangePreset;
              onChange({ preset, startDate: value.startDate, endDate: value.endDate });
            }}
            className="w-40"
          >
            {PRESETS.map((preset) => (
              <option key={preset.value} value={preset.value}>
                {preset.label}
              </option>
            ))}
          </Select>
        </div>
      </div>

      {value.preset === 'custom' ? (
        <>
          <div className="flex flex-col gap-1">
            <label htmlFor="date-range-start" className="text-[11px] font-medium text-muted-fg">
              From
            </label>
            <Input
              id="date-range-start"
              type="date"
              value={value.startDate ?? ''}
              onChange={(event) => onChange({ ...value, startDate: event.target.value })}
              className="w-38"
              aria-invalid={invalid}
            />
          </div>
          <div className="flex flex-col gap-1">
            <label htmlFor="date-range-end" className="text-[11px] font-medium text-muted-fg">
              To
            </label>
            <Input
              id="date-range-end"
              type="date"
              value={value.endDate ?? ''}
              onChange={(event) => onChange({ ...value, endDate: event.target.value })}
              className="w-38"
              aria-invalid={invalid}
            />
          </div>
          {invalid ? (
            <p className="pb-2 text-xs text-loss" role="alert">
              End date must be after start date.
            </p>
          ) : null}
        </>
      ) : null}
    </div>
  );
}
