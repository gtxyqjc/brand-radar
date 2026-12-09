import { cva, type VariantProps } from 'class-variance-authority'
import { clsx } from 'clsx'
import type { ComponentProps } from 'react'
import { twMerge } from 'tailwind-merge'

// shadcn/ui Button pattern, styled with the Brand Radar tokens.
const variants = cva('button', {
  variants: { variant: { default: 'button-primary', outline: 'button-outline', ghost: 'button-ghost' }, size: { default: '', icon: 'button-icon', small: 'button-small' } },
  defaultVariants: { variant: 'default', size: 'default' },
})
export function Button({ className, variant, size, type = 'button', ...props }: ComponentProps<'button'> & VariantProps<typeof variants>) {
  return <button type={type} className={twMerge(clsx(variants({ variant, size }), className))} {...props} />
}
