'use client';
export type FocusPlan={total_minutes:number;blocks:number[];break_minutes:number;reserved_minutes:number;dedicated_seconds:number;remaining_seconds:number;next_block_seconds:number;block_number:number;planned_blocks:number;extra_block:boolean};
export function FocusPlanPreview({minutes,rest}:{minutes:number;rest:number}){
  const count=Math.ceil(Math.max(0,minutes)/30),pause=Math.max(5,rest);
  if(!count)return null;
  return <p className="focus-plan-preview" role="status">{minutes} min de dedicação prevista · {count} bloco{count===1?'':'s'} de até 30 min · pausa de {pause} min após cada bloco. Janela prevista: {minutes+count*pause} min, incluindo a recuperação final. O próximo foco começa quando você clicar.</p>;
}
