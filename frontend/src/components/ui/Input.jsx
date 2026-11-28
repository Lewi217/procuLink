import React, { useId } from 'react';
import './Input.css';

const Input = React.forwardRef(({ label, error, className = '', id, ...props }, ref) => {
  const autoId = useId();
  const inputId = id || autoId;
  return (
    <div className={`input-group ${className}`}>
      {label && <label className="input-label" htmlFor={inputId}>{label}</label>}
      <input ref={ref} id={inputId} className={`input-field ${error ? 'input-error' : ''}`} aria-invalid={!!error} {...props} />
      {error && <span className="input-error-msg">{error}</span>}
    </div>
  );
});

Input.displayName = 'Input';
export default Input;
