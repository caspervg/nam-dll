#pragma once

#include "NetworkStubs.h"
#include "cIGZUnknown.h"
#include "cISC4NetworkLotManager.h"
#include "cISC4NetworkOccupant.h"
#include "cISC4TrafficSimulator.h"

#include <array>
#include <cstddef>
#include <cstdint>

// Game functions, struct offsets, vtable slots and patch sites used by the
// tunnel portal tool. Everything here is specific to the Windows SimCity 4
// 1.1.641 executable.
//
// Keep this file free of logic: it is the one place to check when an address
// turns out to be wrong.
namespace TunnelPortal::Game
{
	// Reference to a field at a raw byte offset in a game object. Used for the
	// fields in the Field namespace below, which have no SDK declaration.
	template <typename T>
	T& FieldAt(void* object, size_t offset)
	{
		return *reinterpret_cast<T*>(reinterpret_cast<uint8_t*>(object) + offset);
	}

	template <typename T>
	const T& FieldAt(const void* object, size_t offset)
	{
		return *reinterpret_cast<const T*>(reinterpret_cast<const uint8_t*>(object) + offset);
	}

	// --- Functions we call ---------------------------------------------------

	// cSC4NetworkTool::InsertTunnelPiece
	// Creates one tunnel portal occupant on a prepared cell. Takes the exemplar
	// ID from the vector at cSC4NetworkTool + Field::kToolTunnelExemplarIds.
	using pfn_InsertTunnelPiece = cISC4NetworkOccupant* (__thiscall*)(
		cSC4NetworkTool* tool,
		uint8_t direction,
		uint8_t sequenceIndex,
		cSC4NetworkCellInfo* cellInfo);
	inline const pfn_InsertTunnelPiece InsertTunnelPiece =
		reinterpret_cast<pfn_InsertTunnelPiece>(0x00628390);

	// cSC4NetworkTool::tSolvedCell: the piece a solved cell gets.
	struct SolvedCell
	{
		uint32_t pieceId = 0;
		uint8_t rotationAndFlip = 0;  // bits 0-1 rotation, bit 7 flip
		uint32_t unknown = 0;
	};
	static_assert(sizeof(SolvedCell) == 0xc);

	// cSC4NetworkTool::InsertNetworkOccupant (vtable +0x120, Mac +0x128)
	// Replaces the occupant of a cell with a plain network piece. The exemplar
	// is looked up in the network's group. occupantList may be null.
	using pfn_InsertNetworkOccupant = void (__thiscall*)(
		cSC4NetworkTool* tool,
		cSC4NetworkCellInfo* cellInfo,
		const SolvedCell* solvedCell,
		void* occupantList);
	inline const pfn_InsertNetworkOccupant InsertNetworkOccupant =
		reinterpret_cast<pfn_InsertNetworkOccupant>(0x006278a0);

	// cSC4NetworkLotManager::UpdateLot
	// Gives a usable occupant its T21 lot and props. The game never calls it
	// for an Avenue occupant with a Light Rail, Monorail, Highway or tunnel
	// flag: UpdateRoadStyle (0x0060f510) returns first on mask 0x40280304.
	using pfn_UpdateNetworkLot = void (__thiscall*)(
		cISC4NetworkLotManager* lotManager,
		cISC4NetworkOccupant* occupant,
		uint32_t x,
		uint32_t z,
		int32_t zoneType,
		int32_t wealthType);
	inline const pfn_UpdateNetworkLot UpdateNetworkLot =
		reinterpret_cast<pfn_UpdateNetworkLot>(0x0060e2d0);

	// cSC4NetworkLotManager::DoNetworkOccupantRemoved
	// Deletes the T21 lot and all props of the occupant's cell.
	using pfn_DoNetworkOccupantRemoved = void (__thiscall*)(
		cISC4NetworkLotManager* lotManager,
		cISC4NetworkOccupant* occupant);
	inline const pfn_DoNetworkOccupantRemoved DoNetworkOccupantRemoved =
		reinterpret_cast<pfn_DoNetworkOccupantRemoved>(0x0060d8b0);

	// cSC4NetworkTunnelOccupant::SetOtherEndOccupant
	// Points one portal at the occupant on the far side of the tunnel.
	using pfn_SetOtherEndOccupant = void (__thiscall*)(
		cIGZUnknown* tunnel,
		cISC4NetworkOccupant* otherEnd);
	inline const pfn_SetOtherEndOccupant SetOtherEndOccupant =
		reinterpret_cast<pfn_SetOtherEndOccupant>(0x00647530);

	// cSC4NetworkTunnelOccupant::GetOtherEndOccupant
	// The occupant at the far side of the tunnel (this + 0x1d0), not AddRef'd.
	using pfn_GetOtherEndOccupant = cISC4NetworkOccupant* (__thiscall*)(cIGZUnknown* tunnel);
	inline const pfn_GetOtherEndOccupant GetOtherEndOccupant =
		reinterpret_cast<pfn_GetOtherEndOccupant>(0x00647570);

	// cSC4TrafficNetworkMap::InitializeTunnelPaths
	// Walks every network occupant and, for each tunnel with a linked other
	// end, re-runs pathInfo->InitTunnelPath (MakeTunnelPaths) without any
	// custom facing context. Its only caller is 0x004ae4e0, slot 0 of the
	// vtable at 0x00a8fee4.
	using pfn_InitializeTunnelPaths = void (__thiscall*)(void* trafficNetworkMap);
	inline const pfn_InitializeTunnelPaths InitializeTunnelPaths =
		reinterpret_cast<pfn_InitializeTunnelPaths>(0x004adf50);

	// cSC4TrafficSimulator::DoTunnelChanged
	// Adds or removes a portal from the simulator's tunnel registry.
	using pfn_DoTunnelChanged = void (__thiscall*)(
		cISC4TrafficSimulator* trafficSimulator,
		cIGZUnknown* tunnel,
		bool added);
	inline const pfn_DoTunnelChanged DoTunnelChanged =
		reinterpret_cast<pfn_DoTunnelChanged>(0x007140e0);

	// cSC4TrafficSimulator::DoConnectionsChanged
	// Re-solves connectivity over the given cell rectangle.
	using pfn_DoConnectionsChanged = void (__thiscall*)(
		cISC4TrafficSimulator* trafficSimulator,
		uint32_t startX,
		uint32_t startZ,
		uint32_t endX,
		uint32_t endZ);
	inline const pfn_DoConnectionsChanged DoConnectionsChanged =
		reinterpret_cast<pfn_DoConnectionsChanged>(0x0071a860);

	// cSC4TrafficSimulator inverse maximum speed, float[9 travel modes][13
	// network types]. ReadSimulatorTunableValues (0x00716ae0) fills it, with
	// FLT_MAX where the traffic simulator exemplar gives speed 0.
	// DoTunnelChanged (0x007140e0) reads it for the tunnel costs.
	constexpr size_t kTravelModeCount = 9;
	constexpr size_t kNetworkTypeCount = 13;
	using InverseMaximumSpeedTable = float[kTravelModeCount][kNetworkTypeCount];
	inline const InverseMaximumSpeedTable& InverseMaximumSpeed =
		*reinterpret_cast<const InverseMaximumSpeedTable*>(0x00b4b110);

	// cSC4TrafficSimulator::GetNetworkInfo
	// Also the call FloodSubnetwork makes in its tunnel branch, which we wrap.
	using pfn_TrafficSimGetNetworkInfo = void* (__thiscall*)(
		void* trafficSimulator,
		uint32_t networkType,
		uint32_t x,
		uint32_t z);
	inline const pfn_TrafficSimGetNetworkInfo TrafficSimGetNetworkInfo =
		reinterpret_cast<pfn_TrafficSimGetNetworkInfo>(0x0070FB30);

	// cSC4PathFinder::AddTripNode
	// Queues one step of a route. We hook the call FindPath makes for tunnels.
	using pfn_AddTripNode = void (__thiscall*)(
		void* pathFinder,
		uint32_t x,
		uint32_t z,
		uint8_t edge,
		uint8_t travelMode,
		float cost,
		int currentNode,
		float heuristic,
		char outOfBounds);
	inline const pfn_AddTripNode AddTripNode =
		reinterpret_cast<pfn_AddTripNode>(0x006d8fa0);

	// --- Global game data ----------------------------------------------------

	// sNetworkTypeInfo: one cSC4NetworkTypeInfo per eNetworkType, loaded from
	// each network's PlacementParams exemplar (type 0x6534284A, group
	// 0x083444E0). Confirmed from PlaceNetwork's "imul eax,eax,0x114 /
	// add eax,0xb452c8" prologue.
	inline constexpr uint32_t kNetworkTypeInfoBase = 0x00b452c8;
	inline constexpr size_t kNetworkTypeInfoStride = 0x114;

	namespace NetworkTypeInfo
	{
		// MaxTerrainHtIncrease, property 0xC7B36CA4.
		constexpr size_t kMaxTerrainHeightIncrease = 0x5c;  // float
		// MaxTerrainHtDecrease, property 0xC7B36CA5.
		constexpr size_t kMaxTerrainHeightDecrease = 0x60;  // float
	}

	inline void* NetworkTypeInfoFor(uint32_t networkType)
	{
		return reinterpret_cast<void*>(
			kNetworkTypeInfoBase + networkType * kNetworkTypeInfoStride);
	}

	// --- Virtual calls -------------------------------------------------------

	// cSC4NetworkTunnelOccupant::GetPathInfo, vtable slot 0x31 (byte offset 0xC4).
	inline void* GetTunnelPathInfo(cIGZUnknown* tunnel)
	{
		using pfn = void* (__thiscall*)(cIGZUnknown*);
		void** const vtable = *reinterpret_cast<void***>(tunnel);
		return reinterpret_cast<pfn>(vtable[0x31])(tunnel);
	}

	// cSC4PathInfo::InitTunnelPath, vtable slot 0x20 (byte offset 0x80).
	// Rebuilds the path map of `self` by stitching it to `otherEnd`.
	inline void InitTunnelPath(void* pathInfo, cIGZUnknown* self, cIGZUnknown* otherEnd)
	{
		using pfn = void (__thiscall*)(void*, cIGZUnknown*, cIGZUnknown*);
		void** const vtable = *reinterpret_cast<void***>(pathInfo);
		reinterpret_cast<pfn>(vtable[0x20])(pathInfo, self, otherEnd);
	}

	// cSC4NetworkTool::CanTilesBeSupportedOnTerrain, vtable slot 0x38
	// (byte offset 0xE0). Windows base implementation is at 0x00644b20, but
	// cSC4UndergroundNetworkTool overrides it, so always dispatch virtually.
	inline bool CanTilesBeSupportedOnTerrain(cSC4NetworkTool* tool, uint32_t networkType)
	{
		using pfn = bool (__thiscall*)(cSC4NetworkTool*, uint32_t);
		void** const vtable = *reinterpret_cast<void***>(tool);
		return reinterpret_cast<pfn>(vtable[0x38])(tool, networkType);
	}

	// cSC4TrafficNetworkMap::GetNetworkInfo, vtable slot 8.
	// Returns the map entry for a cell, or null when the cell carries no network
	// matching networkMask (a 1 << eNetworkType bit set).
	inline void* GetTrafficNetworkInfo(
		void* trafficNetworkMap,
		int32_t x,
		int32_t z,
		uint32_t networkMask,
		bool includeUnbuilt)
	{
		using pfn = void* (__thiscall*)(void*, int32_t, int32_t, uint32_t, bool);
		void** const vtable = *reinterpret_cast<void***>(trafficNetworkMap);
		if (!vtable || !vtable[8])
		{
			return nullptr;
		}

		return reinterpret_cast<pfn>(vtable[8])(
			trafficNetworkMap, x, z, networkMask, includeUnbuilt);
	}

	// --- Fields on objects with no full declaration --------------------------

	namespace Field
	{
		// cSC4NetworkTool
		constexpr size_t kToolPlacingMode = 0x50;         // uint8_t
		// Failure code from the last PlaceNetwork attempt. Resolved to a message
		// through LTEXT group 0x2A592FD1, instance = the code:
		//   0xF0000001 Cannot place network on this terrain type
		//   0xF0000002 Cannot place on top of reserved tiles
		//   0xF0000003 (bridge drag guidance)
		//   0xF0000004 (tunnel drag guidance)
		//   0xF0000005 Cannot build highway intersection
		//   0xF0000006 Unsuitable grade for construction   (SmoothenNetwork failed)
		//   0xF0000007 Unsuitable area to build network.   (SolveNetwork failed)
		//   0xF0000008 Failed Smoothing Terrain (CanTilesBeSupportedOnTerrain failed)
		constexpr size_t kToolFailureCode = 0x20c;        // uint32_t
		constexpr size_t kToolTunnelExemplarIds = 0x2E4;  // uint32_t*, indexed by sequence

		// cSC4NetworkCellInfo. 0x53 is isImmovable in NetworkStubs.h; both bytes
		// are what native InsertTunnelPieces sets before inserting a piece.
		//
		// 0x51 is only a hint: InsertRangeConstraintsForCell turns it into an
		// InsertPreferredValueConstraint, which the satisfier may overrule. The
		// hard pin is isImmovable, which switches the same function over to
		// InsertFixedVertex for all four vertices.
		constexpr size_t kCellTunnelMarker = 0x51;        // uint8_t
		constexpr size_t kCellImmovable = 0x53;           // uint8_t

		// Four corner heights, in the order of cSC4NetworkCellInfo::vertices.
		// The values InsertFixedVertex pins each vertex to when a cell is
		// immovable; seeded from cISC4NetworkOccupant::GetVertexHeights.
		constexpr size_t kCellCornerHeights = 0x58;       // float[4]

		// cSC4NetworkTool drag geometry. kToolDraggedCells is the begin pointer
		// of a std::vector<SC4Point<uint32_t>> holding every cell of the current
		// drag; kToolDraggedCellsEnd is its end pointer.
		constexpr size_t kToolDraggedCells = 0x60;        // SC4Point<uint32_t>*
		constexpr size_t kToolDraggedCellsEnd = 0x64;     // SC4Point<uint32_t>*

		// cSC4NetworkOccupant, from its cISC4NetworkOccupant pointer. PieceId
		// (0x00459960) returns it, and the T21 manager matches on it. Only
		// SetQuadDraw (0x0061b490) writes it: InsertNetworkOccupant calls that,
		// InsertTunnelPiece does not.
		constexpr size_t kOccupantPieceId = 0xfc;         // uint32_t

		// cSC4TrafficSimulator
		constexpr size_t kTrafficSimTunnelMap = 0xc8;     // Raw::TunnelMap

		// cSC4PathInfo
		constexpr size_t kPathInfoPathMap = 0x1c;         // Raw::PathMap
	}

	// --- Instructions we overwrite -------------------------------------------

	namespace Site
	{
		// Inside cSC4NetworkTool::PlaceNetwork (0x0063b830): the only call to
		// cSC4NetworkTool::InsertTunnelPieces (0x006287d0). In placing mode the
		// callee returns on the first tunnel whose portals share neither a row
		// nor a column, so diagonal drags get no tunnel. Redirected so diagonal
		// tunnels can be placed; the original stays callable through
		// cSC4NetworkTool::InsertTunnelPieces.
		constexpr uint32_t kPlaceNetworkInsertTunnelPiecesCall = 0x0063bcbb;
		constexpr uint32_t kPlaceNetworkInsertTunnelPiecesCallRel = 0xFFFECB10;

		// Inside cSC4NetworkTool::PlaceNetwork: the only call to
		// cSC4NetworkTool::IdentifyTunnelCells (0x00639490), after
		// "lea eax,[esp+0x48]; push eax; mov ecx,esi". The callee (and
		// FindTunnelEnd, 0x00638770) only considers steps below
		// straightStepCount, so the 45 degree part of a drag never gets a
		// tunnel. Redirected to detect tunnels there too.
		constexpr uint32_t kPlaceNetworkIdentifyTunnelCellsCall = 0x0063b977;
		constexpr uint32_t kPlaceNetworkIdentifyTunnelCellsCallRel = 0xFFFFDB14;

		// Inside 0x004ae4e0: the only call to InitializeTunnelPaths, after
		// "mov ecx,esi". Redirected for a diagnostic call-stack trace; the
		// function's own prologue cannot take a 6-byte inline hook (its sixth
		// byte starts a mov).
		constexpr uint32_t kInitializeTunnelPathsCall = 0x004ae6c6;
		constexpr uint32_t kInitializeTunnelPathsCallRel = 0xFFFFF885;

		// Inside cSC4PathInfo::MakeTunnelPaths (0x0053FD70): the 6-byte
		// "call [edx+0xC4]" right after the direction-assignment branches.
		// Hooked to override the direction the function derived from cell
		// coordinates.
		constexpr uint32_t kMakeTunnelPathsDirection = 0x0053FDEE;

		// Also in MakeTunnelPaths: "push eax; mov ecx,ebx; lea ebp,[esi+8]",
		// immediately before peerPathInfo->GetPath(key, 0). Hooked to rewrite
		// the path key looked up on the peer portal.
		constexpr uint32_t kMakeTunnelPathsPeerKey = 0x0053FE31;

		// Inside cSC4PathFinder::FindPath's tunnel branch: the call to
		// AddTripNode. Redirected so we can correct the arrival edge for custom
		// portal pairs.
		constexpr uint32_t kFindPathTunnelAddTripNodeCall = 0x006d9aCF;
		constexpr uint32_t kFindPathTunnelAddTripNodeCallRel = 0xFFFFF4CC;

		// Inside cSC4TrafficSimulator::FloodSubnetwork (0x00717ec0), tunnel
		// branch: the call to GetNetworkInfo. Redirected for the same reason.
		constexpr uint32_t kFloodSubnetworkGetNetworkInfoCall = 0x00718215;
		constexpr uint32_t kFloodSubnetworkGetNetworkInfoCallRel = 0xFFFF7916;

		// Inside cSC4TrafficSimulator::DoMessage (0x007241b0): the only call to
		// DoTunnelChanged, for an inserted or removed tunnel occupant.
		// Redirected so that the record keeps the costs of all its networks.
		constexpr uint32_t kTrafficSimDoMessageTunnelChangedCall = 0x00724497;
		constexpr uint32_t kTrafficSimDoMessageTunnelChangedCallRel = 0xFFFEFC44;

		// Inside cSC4NetworkLotManager::DoMessage (0x0060fc30): the call to
		// DoNetworkOccupantRemoved for an occupant that left its cell.
		// Redirected so that a new ramp tile gets its T21 lot after the call.
		constexpr uint32_t kLotManagerOccupantRemovedCall = 0x0060feaf;
		constexpr uint32_t kLotManagerOccupantRemovedCallRel = 0xFFFFD9FC;

		// Inside cSC4NetworkTool::PlaceNetwork (0x0063b830): the 6-byte
		// "call [edx+0xe0]" to CanTilesBeSupportedOnTerrain, taken once
		// SmoothenNetwork has already succeeded. Returning false here is what
		// produces failure code 0xF0000008, "Failed Smoothing Terrain".
		//
		// Replaced with a 5-byte "call rel32" plus one NOP, so the hook can widen
		// the terrain height limits for drags that run alongside a portal.
		constexpr uint32_t kPlaceNetworkCanTilesBeSupportedCall = 0x0063bb6b;
		constexpr std::array<uint8_t, 6> kPlaceNetworkCanTilesBeSupportedBytes = {
			0xFF, 0x92, 0xE0, 0x00, 0x00, 0x00
		};
	}
}
