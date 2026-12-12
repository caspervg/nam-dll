#include "PieceInserter.h"

#include "GameAddresses.h"
#include "Logger.h"
#include "NetworkStubs.h"
#include "SC4List.h"
#include "GZCLSIDDefs.h"
#include "cISC4NetworkOccupant.h"
#include "cISC4Occupant.h"
#include "cIGZUnknown.h"

namespace TunnelPortal::PieceInserter
{
	namespace
	{
		namespace Game = TunnelPortal::Game;
		namespace Field = TunnelPortal::Game::Field;

		constexpr uint32_t kNetworkTunnelOccupantID = GZCLSID::kcSC4NetworkTunnelOccupant;

		// networkTypeFlags bit InsertTunnelPieces sets on a tunnel endpoint cell.
		constexpr uint32_t kTunnelCellNetworkFlag = 0x00080000;
	}

	PlacementStateScope::PlacementStateScope(cSC4NetworkTool* tool)
		: tool(tool),
		  oldPlacingMode(tool ? Game::FieldAt<uint8_t>(tool, Field::kToolPlacingMode) : 0),
		  oldFailureCode(tool ? Game::FieldAt<uint32_t>(tool, Field::kToolFailureCode) : 0)
	{
		if (tool)
		{
			Game::FieldAt<uint8_t>(tool, Field::kToolPlacingMode) = 1;
			Game::FieldAt<uint32_t>(tool, Field::kToolFailureCode) = 0;
		}
	}

	PlacementStateScope::~PlacementStateScope()
	{
		if (tool)
		{
			Game::FieldAt<uint8_t>(tool, Field::kToolPlacingMode) = oldPlacingMode;
			Game::FieldAt<uint32_t>(tool, Field::kToolFailureCode) = oldFailureCode;
		}
	}

	cSC4NetworkCellInfo* GetEndpointCell(cSC4NetworkTool* tool, const Endpoint& endpoint)
	{
		if (!tool)
		{
			return nullptr;
		}

		const uint32_t xz = (endpoint.z << 16) | endpoint.x;
		cSC4NetworkCellInfo* const cellInfo = tool->GetCellInfo(xz);
		if (!cellInfo)
		{
			return nullptr;
		}

		if ((cellInfo->networkTypeFlags & Geometry::NetworkMask(endpoint.networkType)) == 0)
		{
			return nullptr;
		}

		return cellInfo;
	}

	void PrepareEndpointCell(cSC4NetworkCellInfo* cellInfo)
	{
		if (!cellInfo)
		{
			return;
		}

		// Native InsertTunnelPieces only marks these bytes before inserting; its
		// cell edge topology comes from the solved drag. Our source cells are
		// existing network tiles, so retain their network-specific topology
		// instead of substituting Avenue-derived masks for Highway, Ground
		// Highway, or perpendicular portal orientations.
		cellInfo->networkTypeFlags |= kTunnelCellNetworkFlag;
		Game::FieldAt<uint8_t>(cellInfo, Field::kCellTunnelMarker) = 1;
		Game::FieldAt<uint8_t>(cellInfo, Field::kCellImmovable) = 1;
	}

	cISC4NetworkOccupant* InsertWithStyle(
		cSC4NetworkTool* tool,
		uint8_t direction,
		uint8_t sequenceIndex,
		cSC4NetworkCellInfo* cellInfo,
		const Styles::Style& style)
	{
		if (style.useNativeExemplars)
		{
			return Game::InsertTunnelPiece(tool, direction, sequenceIndex, cellInfo);
		}
		if (sequenceIndex >= style.tileCount)
		{
			return nullptr;
		}

		// The paired facade models use a fixed north/south half order, while the
		// native sequence slots also select direction-dependent path, rotation,
		// and height arrays. A quarter-turn onto the east/west axis reverses only
		// the facade model halves; keep sequenceIndex for every native array.
		const uint8_t styleExemplarIndex =
			style.tileCount == 2 && (direction & 1) != 0
				? static_cast<uint8_t>(sequenceIndex ^ 1)
				: sequenceIndex;
		if (style.portalExemplarIds[styleExemplarIndex] == 0)
		{
			return nullptr;
		}

		// InsertTunnelPiece takes the exemplar ID from a vector on the tool.
		// Substituting one element around the native call preserves all native
		// rotation, height, occupant, and path initialization behavior.
		uint32_t* const exemplarIds =
			Game::FieldAt<uint32_t*>(tool, Field::kToolTunnelExemplarIds);
		if (!exemplarIds)
		{
			return nullptr;
		}

		if (sequenceIndex >= tool->tunnelRotations.size()
			|| sequenceIndex >= tool->tunnelModelHeights.size())
		{
			return nullptr;
		}

		// InsertTunnelPiece raises the two mouth-side corners by the model
		// height. A style can set its own height. FLUPs use 0 and stay flat.
		uint32_t& rotation = tool->tunnelRotations.begin()[sequenceIndex];
		float& modelHeight = tool->tunnelModelHeights.begin()[sequenceIndex];
		const uint32_t nativeExemplarId = exemplarIds[sequenceIndex];
		const uint32_t nativeRotation = rotation;
		const float nativeModelHeight = modelHeight;
		exemplarIds[sequenceIndex] = style.portalExemplarIds[styleExemplarIndex];
		rotation = nativeRotation + style.rotationOffset;
		if (style.mouthHeight)
		{
			modelHeight = *style.mouthHeight;
		}
		cISC4NetworkOccupant* const occupant =
			Game::InsertTunnelPiece(tool, direction, sequenceIndex, cellInfo);
		modelHeight = nativeModelHeight;
		rotation = nativeRotation;
		exemplarIds[sequenceIndex] = nativeExemplarId;

		// A tunnel piece gets no piece ID, so T21 props never match it. Use
		// the style exemplar ID, as NAM T21s for FLUP portals expect.
		if (occupant)
		{
			const uint32_t pieceId = style.portalExemplarIds[styleExemplarIndex];
			Game::FieldAt<uint32_t>(occupant, Field::kOccupantPieceId) = pieceId;
			if (occupant->PieceId() != pieceId)
			{
				Logger::GetInstance().WriteLineFormatted(
					LogLevel::Error,
					"TunnelPortalTool: the %s portal props may not show. The piece ID did not take (%08X).",
					style.name.c_str(),
					occupant->PieceId());
			}
		}
		return occupant;
	}

	bool FindApproachCells(
		cSC4NetworkTool* tool,
		const Endpoint& portal,
		uint8_t direction,
		const Styles::Style& style,
		std::vector<cSC4NetworkCellInfo*>& cellsOut)
	{
		cellsOut.clear();
		const uint8_t inward = Geometry::TunnelPieceDirectionToPathDirection(direction);
		const uint8_t outward = inward ^ 2;
		const auto edge = [](uint32_t edges, uint8_t side) { return (edges >> (side * 8)) & 0xff; };

		for (size_t i = 1; i <= style.approachExemplarIds.size(); ++i)
		{
			Endpoint cell = portal;
			cell.x += kNextX[outward] * static_cast<int32_t>(i);
			cell.z += kNextZ[outward] * static_cast<int32_t>(i);
			cSC4NetworkCellInfo* const cellInfo = GetEndpointCell(tool, cell);
			if (!cellInfo)
			{
				return false;
			}

			// Only a straight tile that leads to the portal can take a ramp piece.
			const uint32_t edges = cellInfo->edgesPerNetwork[static_cast<uint32_t>(portal.networkType)];
			if (edge(edges, inward) == 0
				|| edge(edges, (inward + 1) & 3) != 0
				|| edge(edges, (inward + 3) & 3) != 0)
			{
				return false;
			}
			cellsOut.push_back(cellInfo);
		}
		return true;
	}

	void InsertApproachTiles(
		cSC4NetworkTool* tool,
		const std::vector<cSC4NetworkCellInfo*>& cells,
		const cISC4NetworkOccupant* portalOccupant,
		const Styles::Style& style)
	{
		if (!portalOccupant)
		{
			return;
		}

		// The ramp pieces of a FLUP share one rotation with the portal tile
		// (NAM RUL2 for 0x53E70000 to 0x53E70020).
		Game::SolvedCell solvedCell;
		solvedCell.rotationAndFlip = portalOccupant->GetRotation() & 3;
		for (size_t i = 0; i < cells.size() && i < style.approachExemplarIds.size(); ++i)
		{
			solvedCell.pieceId = style.approachExemplarIds[i];
			// The game adds a reference before it appends, and the list releases it.
			SC4List<cISC4NetworkOccupant*> occupants;
			Game::InsertNetworkOccupant(tool, cells[i], &solvedCell, &occupants);
			for (cISC4NetworkOccupant* const occupant : occupants)
			{
				MarkOccupantUsable(occupant, "approach");
			}
		}
	}

	bool QueryTunnelOccupant(
		cISC4NetworkOccupant* occupant,
		cRZAutoRefCount<cIGZUnknown>& tunnelOccupant)
	{
		if (!occupant)
		{
			return false;
		}

		return occupant->QueryInterface(kNetworkTunnelOccupantID, tunnelOccupant.AsPPVoid()) && tunnelOccupant;
	}

	void MarkOccupantUsable(cISC4NetworkOccupant* occupant, const char* label)
	{
		Logger& logger = Logger::GetInstance();

		if (!occupant)
		{
			logger.WriteLineFormatted(LogLevel::Error,
				"TunnelPortalTool: cannot mark %s occupant usable, occupant is null.", label);
			return;
		}

		cISC4Occupant* const baseOccupant = occupant->AsOccupant();
		if (!baseOccupant)
		{
			logger.WriteLineFormatted(LogLevel::Error,
				"TunnelPortalTool: cannot mark %s occupant visible, AsOccupant returned null.", label);
			return;
		}

		// Mirrors cSC4NetworkConstructionCrew::MarkOccupantUsable. The immovable
		// flag committed portals also need is applied separately, once the pair
		// is registered with the traffic simulator; see
		// TerrainPinning::MarkCommittedPortalsImmovable.
		occupant->ClearNetworkFlag(0x4000);
		baseOccupant->SetVisibility(true, true);
		occupant->SetNetworkFlag(0x10000000);
	}
}
