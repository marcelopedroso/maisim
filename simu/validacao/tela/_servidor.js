// O ambiente do simulador de teste (a porta dele no perfil de teste), para os testes de tela que leem as pastas dele: o
// mesmo que o ../_servidor.py (no Linux, o /proc do processo; no Windows, o perfil de teste), chamado com o Python do ci.py
// (MAISIM_PYTHON) ou o python3. As portas, os endereços e as pastas da instância de teste também saem daqui (PERFIL,
// PORTA_*, *_URL, PASTA_*): do perfil de teste (config/teste.env), lido pelo ../_servidor.py --perfil.
const { execFileSync } = require("child_process");
const path = require("path");
const py = (args) => JSON.parse(execFileSync(process.env.MAISIM_PYTHON || "python3", [path.join(__dirname, "..", "_servidor.py"), ...args]).toString());
const PERFIL = exports.PERFIL = py(["--perfil"]);
const porta = (n) => Number(PERFIL["MAISIM_PORTA_" + n]);
Object.assign(exports, {
  PORTA_PAGINA: porta("PAGINA"), PORTA_SIMU: porta("SIMU"), PORTA_SCOPE: porta("SCOPE"),
  PORTA_PAGINA_ISOLADA: porta("PAGINA_ISOLADA"), PORTA_SCOPE_ISOLADO: porta("SCOPE_ISOLADO"),
  PAGINA_URL: "http://localhost:" + porta("PAGINA"), SIMU_URL: "http://localhost:" + porta("SIMU"),   // sem a "/" do fim
  SCOPE_URL: "http://localhost:" + porta("SCOPE"),
  PASTA_DADOS: PERFIL.MAISIM_DADOS, PASTA_SALVOS: PERFIL.MAISIM_SALVOS, PASTA_BIBLIOTECA: PERFIL.MAISIM_BIBLIOTECA,
  PASTA_RODADAS: PERFIL.MAISIM_RODADAS, PASTA_SIMU_CACHE: PERFIL.MAISIM_SIMU_CACHE,
});
exports.ambiente = (p = exports.PORTA_SIMU) => py([String(p)]);
// [porta, tela] da instância à parte de um teste que sobe o próprio MaiSim pelo lançador: a regra fica só no a_parte do
// ../_servidor.py (no perfil de teste, o fecha_pagina_tela na 7220–7226 e na :722)
exports.aParte = (teste) => py(["--a-parte", teste]);
