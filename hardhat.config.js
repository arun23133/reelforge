/** Hardhat config for the ReelForge provenance/royalty contracts.
 *
 * Testnet only. Set PRIVATE_KEY (a throwaway testnet key — never a mainnet
 * key, never commit it) and optionally SEPOLIA_RPC_URL in your environment.
 * Contracts are unaudited; see docs/BLOCKCHAIN.md.
 */
require("@nomicfoundation/hardhat-toolbox");

const PRIVATE_KEY = process.env.PRIVATE_KEY || "";
const accounts = PRIVATE_KEY ? [PRIVATE_KEY] : [];

module.exports = {
  solidity: {
    version: "0.8.20",
    settings: { optimizer: { enabled: true, runs: 200 } },
  },
  paths: { sources: "./contracts", tests: "./contracts/test" },
  networks: {
    hardhat: {},
    sepolia: {
      url: process.env.SEPOLIA_RPC_URL || "https://rpc.sepolia.org",
      accounts,
    },
    polygonAmoy: {
      url: process.env.AMOY_RPC_URL || "https://rpc-amoy.polygon.technology",
      accounts,
    },
  },
};
