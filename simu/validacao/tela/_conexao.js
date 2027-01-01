// No Windows, o Node desiste na 1ª tentativa de uma conexão dentro da própria máquina (a libuv tira as repetições do SYN), e um
// teste que abre muitas caía com "connect ETIMEDOUT 127.0.0.1" uma vez a cada ~7 mil (3 de 80 rodadas do scope_envio_online_tela).
// Os outros programas tentam de novo; aqui também. Só o erro de conectar: o pedido ainda não tinha saído, nada vai duas vezes.
exports.insiste = async (pede) => {
  for (let vez = 1; ; vez++) {
    try { return await pede(); } catch (e) {
      if (!(e && e.code === "ETIMEDOUT" && e.syscall === "connect") || vez >= 5) throw e;
      await new Promise((r) => setTimeout(r, 100));
    }
  }
};
