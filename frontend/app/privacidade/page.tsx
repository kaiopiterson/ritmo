import Link from 'next/link';
export default function Privacy() {
  return <main className="policy-page"><Link href="/">Voltar ao Ritmo</Link><h1>Privacidade no Ritmo</h1>
    <p>O Ritmo mantém sua conta, tarefas, projetos e registros no servidor desta instalação, com acesso autenticado por conta.</p>
    <h2>Acesso com Google, opcional</h2><p>Ao escolher entrar ou vincular o Google, o provedor autentica você e compartilha uma identificação estável, seu e-mail verificado e nome. O Ritmo guarda a identificação e o e-mail do vínculo; o nome é usado no cadastro inicial. Não solicita acesso ao Gmail, Drive, agenda ou contatos. Não guarda tokens de acesso ou atualização do Google.</p>
    <p>Vincular uma conta existente exige confirmar o acesso atual ao Ritmo. O e-mail igual, sozinho, não une contas. Tarefas e conversas não são enviadas ao Google para autenticar. Em Conta e acesso é possível conferir o vínculo e removê-lo quando houver acesso por senha; uma conta que depende somente do Google não pode remover seu único acesso.</p>
    <h2>Assistente e conversas a dois</h2><p>O assistente de organização só envia contexto à IA externa com sua autorização. A conversa a dois tem controles próprios de participantes, gravação e compartilhamento. Aceitar termos ou entrar com Google não liga o microfone. O áudio consentido é processado no servidor do Ritmo, não no celular, e pode conter erros de transcrição.</p>
    <p>Saiba os detalhes de áudio, retenção e autorização nos termos exibidos na criação da conta e no módulo de conversa. Para dúvidas ou solicitações sobre os dados desta instalação, use o contato disponibilizado pelo administrador.</p>
    <p>A autenticação também está sujeita às <a href="https://policies.google.com/privacy">informações de privacidade do Google</a>. Uma autorização de login não concede à IA acesso à sua conta Google.</p>
  </main>;
}
