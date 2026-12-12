// TunnelPortalTool
//
// Enables the experimental tunnel portal tool. The behaviour lives in
// src/tunnelportal/; this file only turns the patches on and forwards the
// entry points NAMDllDirector uses. Activate() is defined alongside the UI in
// tunnelportal/ViewInputControl.cpp.
//
// Patch sites installed here, by owning unit (SC4 1.1.641):
//   PathStitcher    0x0053FDEE  MakeTunnelPaths  direction override
//                   0x0053FE31  MakeTunnelPaths  peer path key lookup
//   RouteEdgeFixes  0x006D9ACF  FindPath         tunnel AddTripNode call
//                   0x00718215  FloodSubnetwork  tunnel GetNetworkInfo call
//   TerrainPinning  0x0063BB6B  PlaceNetwork     CanTilesBeSupportedOnTerrain call
//   DiagonalTunnels 0x0063BCBB  PlaceNetwork     InsertTunnelPieces call (separate setting)
//                   0x0063B977  PlaceNetwork     IdentifyTunnelCells call
//   Debug           0x004AE6C6  0x004AE4E0       InitializeTunnelPaths call (call-stack trace)

#include "TunnelPortalTool.h"

#include "tunnelportal/Debug.h"
#include "tunnelportal/DiagonalTunnels.h"
#include "tunnelportal/GameAccess.h"
#include "tunnelportal/PathStitcher.h"
#include "tunnelportal/PieceInserter.h"
#include "tunnelportal/RouteEdgeFixes.h"
#include "tunnelportal/SavedTunnelScanner.h"
#include "tunnelportal/TerrainPinning.h"
#include "tunnelportal/TrafficSimTunnels.h"

#include "cISC4TrafficSimulator.h"

namespace
{
	namespace GameAccess = TunnelPortal::GameAccess;
	namespace RouteEdgeFixes = TunnelPortal::RouteEdgeFixes;
	namespace PathStitcher = TunnelPortal::PathStitcher;
	namespace PieceInserter = TunnelPortal::PieceInserter;
	namespace SavedTunnelScanner = TunnelPortal::SavedTunnelScanner;
	namespace TerrainPinning = TunnelPortal::TerrainPinning;
}

void TunnelPortalTool::Install()
{
	PathStitcher::InstallHooks();
	SavedTunnelScanner::InstallRescanCallback();
	RouteEdgeFixes::InstallHooks();
	TerrainPinning::InstallHooks();
	PieceInserter::InstallHooks();
	TunnelPortal::TrafficSimTunnels::InstallHooks();
}

void TunnelPortalTool::InstallDiagonalTunnels()
{
	TunnelPortal::DiagonalTunnels::InstallHooks();
	// Diagnostic: logs who triggers native tunnel re-stitching.
	TunnelPortal::Debug::InstallInitializeTunnelPathsTrace();
}

void TunnelPortalTool::RefreshCity()
{
	// Safe lifecycle point: rebuild the route-edge table eagerly, doing the
	// path-vector refresh the lazy in-hook rescan skips.
	cISC4TrafficSimulator* const trafficSimulator = GameAccess::GetTrafficSimulator();
	RouteEdgeFixes::Reset(trafficSimulator);
	if (trafficSimulator && SavedTunnelScanner::Scan(trafficSimulator, true))
	{
		RouteEdgeFixes::MarkScanned();
	}

	// Upgrades portals saved before the immovable flag was set at placement.
	TerrainPinning::MarkCommittedPortalsImmovable();
}
