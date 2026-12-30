// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/// @title CreatorRegistry
/// @notice On-chain provenance registry for ReelForge story reels.
/// @dev A creator registers the SHA-256 `content_hash` from a ReelForge
///      provenance manifest (see reelforge/provenance.py) together with a
///      metadata URI (e.g. an IPFS link to the manifest). The registration
///      timestamp + msg.sender are the public, third-party-verifiable
///      proof of authorship: anyone can recompute the file hash and check
///      who registered it first.
///
///      WARNING: unaudited, testnet-ready only. Do not deploy to mainnet
///      or hold real value against this contract without an audit.
contract CreatorRegistry {
    struct Content {
        address creator;
        string metadataURI;
        uint256 registeredAt;
        bool exists;
    }

    /// @notice contentHash (SHA-256, as bytes32) => registration record.
    mapping(bytes32 => Content) private _contents;

    /// @notice All hashes registered by a creator, in registration order.
    mapping(address => bytes32[]) private _byCreator;

    event ContentRegistered(
        bytes32 indexed contentHash,
        address indexed creator,
        string metadataURI,
        uint256 registeredAt
    );
    event MetadataUpdated(
        bytes32 indexed contentHash,
        address indexed creator,
        string metadataURI
    );

    error ZeroHash();
    error EmptyMetadataURI();
    error AlreadyRegistered(bytes32 contentHash, address creator);
    error NotRegistered(bytes32 contentHash);
    error NotCreator(bytes32 contentHash, address caller);

    /// @notice Register a content hash. First registration wins; a hash
    ///         can never be re-registered or taken over.
    /// @param contentHash SHA-256 fingerprint from the provenance manifest.
    /// @param metadataURI URI of the manifest/metadata (e.g. ipfs://...).
    function register(bytes32 contentHash, string calldata metadataURI) external {
        if (contentHash == bytes32(0)) revert ZeroHash();
        if (bytes(metadataURI).length == 0) revert EmptyMetadataURI();
        Content storage existing = _contents[contentHash];
        if (existing.exists) {
            revert AlreadyRegistered(contentHash, existing.creator);
        }
        _contents[contentHash] = Content({
            creator: msg.sender,
            metadataURI: metadataURI,
            registeredAt: block.timestamp,
            exists: true
        });
        _byCreator[msg.sender].push(contentHash);
        emit ContentRegistered(contentHash, msg.sender, metadataURI, block.timestamp);
    }

    /// @notice Update the metadata URI. Only the original creator may.
    function updateMetadataURI(bytes32 contentHash, string calldata metadataURI) external {
        Content storage content = _contents[contentHash];
        if (!content.exists) revert NotRegistered(contentHash);
        if (content.creator != msg.sender) revert NotCreator(contentHash, msg.sender);
        if (bytes(metadataURI).length == 0) revert EmptyMetadataURI();
        content.metadataURI = metadataURI;
        emit MetadataUpdated(contentHash, msg.sender, metadataURI);
    }

    /// @notice True if `creator` is the registered owner of `contentHash`.
    function verifyOwnership(bytes32 contentHash, address creator)
        external
        view
        returns (bool)
    {
        Content storage content = _contents[contentHash];
        return content.exists && content.creator == creator;
    }

    /// @notice Full registration record for a hash (reverts if unknown).
    function getContent(bytes32 contentHash)
        external
        view
        returns (address creator, string memory metadataURI, uint256 registeredAt)
    {
        Content storage content = _contents[contentHash];
        if (!content.exists) revert NotRegistered(contentHash);
        return (content.creator, content.metadataURI, content.registeredAt);
    }

    /// @notice Every hash a creator has registered.
    function contentsOf(address creator) external view returns (bytes32[] memory) {
        return _byCreator[creator];
    }
}
