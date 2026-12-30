const { expect } = require("chai");
const { ethers } = require("hardhat");

describe("CreatorRegistry", function () {
  it("registers, verifies ownership, and rejects duplicates", async function () {
    const [creator, other] = await ethers.getSigners();
    const registry = await ethers.deployContract("CreatorRegistry");
    const hash = ethers.sha256(ethers.toUtf8Bytes("maa-ki-awaaz"));

    await expect(registry.register(hash, "ipfs://manifest"))
      .to.emit(registry, "ContentRegistered");
    expect(await registry.verifyOwnership(hash, creator.address)).to.equal(true);
    expect(await registry.verifyOwnership(hash, other.address)).to.equal(false);
    await expect(registry.connect(other).register(hash, "ipfs://stolen"))
      .to.be.revertedWithCustomError(registry, "AlreadyRegistered");
    await expect(registry.connect(other).updateMetadataURI(hash, "ipfs://x"))
      .to.be.revertedWithCustomError(registry, "NotCreator");
  });
});

describe("RoyaltySplitter", function () {
  it("splits by basis points with pull payments", async function () {
    const [writer, voice, editor, sponsor] = await ethers.getSigners();
    const splitter = await ethers.deployContract("RoyaltySplitter", [
      [writer.address, voice.address, editor.address],
      [5000, 3000, 2000],
    ]);
    await sponsor.sendTransaction({ to: await splitter.getAddress(), value: ethers.parseEther("1") });
    expect(await splitter.releasable(writer.address)).to.equal(ethers.parseEther("0.5"));
    await expect(splitter.release(writer.address))
      .to.emit(splitter, "PaymentReleased")
      .withArgs(writer.address, ethers.parseEther("0.5"));
    expect(await splitter.releasable(writer.address)).to.equal(0n);
    await expect(splitter.release(sponsor.address))
      .to.be.revertedWithCustomError(splitter, "NotPayee");
  });

  it("rejects shares that do not sum to 10000 bps", async function () {
    const [a, b] = await ethers.getSigners();
    await expect(
      ethers.deployContract("RoyaltySplitter", [[a.address, b.address], [5000, 4000]])
    ).to.be.revertedWithCustomError(
      await ethers.getContractFactory("RoyaltySplitter"), "SharesMustSumToTotal");
  });
});
