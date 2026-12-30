/**
 * Deploy CreatorRegistry (+ optionally a RoyaltySplitter) to a testnet.
 *
 * Usage:
 *   npx hardhat run scripts/deploy.js --network sepolia
 *   PAYEES=0xWriter...,0xVoice...,0xEditor... SHARES_BPS=5000,3000,2000 \
 *     npx hardhat run scripts/deploy.js --network sepolia
 *
 * Unaudited contracts — testnet only. See docs/BLOCKCHAIN.md.
 */
const hre = require("hardhat");

async function main() {
  const [deployer] = await hre.ethers.getSigners();
  console.log("Deployer:", deployer.address);
  console.log("Network:", hre.network.name);

  const registry = await hre.ethers.deployContract("CreatorRegistry");
  await registry.waitForDeployment();
  console.log("CreatorRegistry deployed to:", await registry.getAddress());

  const payees = (process.env.PAYEES || "").split(",").map((s) => s.trim()).filter(Boolean);
  const shares = (process.env.SHARES_BPS || "").split(",").map((s) => s.trim()).filter(Boolean);
  if (payees.length && payees.length === shares.length) {
    const splitter = await hre.ethers.deployContract("RoyaltySplitter", [payees, shares]);
    await splitter.waitForDeployment();
    console.log("RoyaltySplitter deployed to:", await splitter.getAddress());
    console.log("Payees:", payees.join(", "), "| shares (bps):", shares.join(", "));
  } else {
    console.log("Skipping RoyaltySplitter (set PAYEES + SHARES_BPS to deploy one).");
  }
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
