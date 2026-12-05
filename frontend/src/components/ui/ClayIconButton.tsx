import { forwardRef, type ButtonHTMLAttributes, type ReactNode } from "react";

interface ClayIconButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  children: ReactNode;
  size?: "sm" | "md";
}

export const ClayIconButton = forwardRef<HTMLButtonElement, ClayIconButtonProps>(
  function ClayIconButton(
    { size = "md", className = "", type = "button", children, ...rest },
    ref
  ) {
    const sizeClass = size === "sm" ? "h-9 w-9" : "h-11 w-11";
    return (
      <button
        ref={ref}
        type={type}
        className={`clay-button inline-flex items-center justify-center rounded-full text-[#24233B] cursor-pointer disabled:cursor-not-allowed disabled:opacity-45 ${sizeClass} ${className}`.trim()}
        {...rest}
      >
        {children}
      </button>
    );
  }
);
