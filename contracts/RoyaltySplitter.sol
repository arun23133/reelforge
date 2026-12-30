// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/// @title RoyaltySplitter
/// @notice Splits ETH payments among reel collaborators (writer, voice
///         artists, editor, ...) by basis points, using the pull-payment
///         ("withdraw") pattern: funds accumulate in the contract and each
///         payee withdraws their own share, so one failing/blocked payee
///         can never block the others.
/// @dev Shares are fixed at deployment and must sum to 10_000 bps (100%).
///      Accounting follows the total-received model: a payee's releasable
///      amount is (balance + totalReleased) * share / 10_000 - released,
///      which stays correct across partial withdrawals and force-sent ETH.
///
///      WARNING: unaudited, testnet-ready only. Do not deploy to mainnet
///      or hold real value in this contract without an audit.
contract RoyaltySplitter {
    uint256 public constant TOTAL_BPS = 10_000;

    address[] private _payees;
    mapping(address => uint256) public sharesBps;
    mapping(address => uint256) public released;
    uint256 public totalReleased;

    event PaymentReceived(address indexed from, uint256 amount);
    event PaymentReleased(address indexed payee, uint256 amount);

    error LengthMismatch();
    error NoPayees();
    error ZeroAddress();
    error ZeroShare();
    error DuplicatePayee(address payee);
    error SharesMustSumToTotal(uint256 actual);
    error NotPayee(address account);
    error NothingToRelease(address payee);
    error TransferFailed(address payee, uint256 amount);

    /// @param payees_ Collaborator wallet addresses.
    /// @param sharesBps_ Each payee's share in basis points (sum = 10_000).
    constructor(address[] memory payees_, uint256[] memory sharesBps_) {
        if (payees_.length != sharesBps_.length) revert LengthMismatch();
        if (payees_.length == 0) revert NoPayees();
        uint256 total;
        for (uint256 i = 0; i < payees_.length; i++) {
            address payee = payees_[i];
            if (payee == address(0)) revert ZeroAddress();
            if (sharesBps_[i] == 0) revert ZeroShare();
            if (sharesBps[payee] != 0) revert DuplicatePayee(payee);
            sharesBps[payee] = sharesBps_[i];
            _payees.push(payee);
            total += sharesBps_[i];
        }
        if (total != TOTAL_BPS) revert SharesMustSumToTotal(total);
    }

    /// @notice Accept royalty payments (sponsorships, licensing, tips).
    receive() external payable {
        emit PaymentReceived(msg.sender, msg.value);
    }

    function payees() external view returns (address[] memory) {
        return _payees;
    }

    /// @notice Amount `payee` can withdraw right now.
    function releasable(address payee) public view returns (uint256) {
        uint256 share = sharesBps[payee];
        if (share == 0) return 0;
        uint256 totalReceived = address(this).balance + totalReleased;
        return (totalReceived * share) / TOTAL_BPS - released[payee];
    }

    /// @notice Withdraw `payee`'s accumulated share to the payee.
    /// @dev Anyone may trigger this; funds only ever go to the payee.
    ///      State is updated before the transfer (checks-effects-interactions).
    function release(address payable payee) external returns (uint256 amount) {
        if (sharesBps[payee] == 0) revert NotPayee(payee);
        amount = releasable(payee);
        if (amount == 0) revert NothingToRelease(payee);
        released[payee] += amount;
        totalReleased += amount;
        (bool ok, ) = payee.call{value: amount}("");
        if (!ok) revert TransferFailed(payee, amount);
        emit PaymentReleased(payee, amount);
    }
}
