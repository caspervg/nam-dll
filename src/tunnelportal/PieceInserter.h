#pragma once

#include "PortalGeometry.h"
#include "Style.h"
#include "cRZAutoRefCount.h"

#include <cstdint>
#include <vector>

class cIGZUnknown;
class cISC4NetworkOccupant;
class cSC4NetworkTool;
class cSC4NetworkCellInfo;

// Placing a single tunnel portal piece: cell lookup, the native insert (with an
// optional custom facade), and the fix-ups the game normally does around it.
namespace TunnelPortal::PieceInserter
{
	// Puts the network tool into single-piece placing mode and clears its
	// failure code for the lifetime of the scope, restoring both afterward.
	// InsertTunnelPiece checks these; a live drag would otherwise fight us.
	class PlacementStateScope
	{
	public:
		explicit PlacementStateScope(cSC4NetworkTool* tool);
		~PlacementStateScope();

		PlacementStateScope(const PlacementStateScope&) = delete;
		PlacementStateScope& operator=(const PlacementStateScope&) = delete;

	private:
		cSC4NetworkTool* tool;
		uint8_t oldPlacingMode;
		uint32_t oldFailureCode;
	};

	// The existing cell at the endpoint, or null when there is none or it does
	// not carry the endpoint's network. Computed on demand, no drag scan needed.
	cSC4NetworkCellInfo* GetEndpointCell(cSC4NetworkTool* tool, const Endpoint& endpoint);

	// Marks a cell as a tunnel endpoint the way native InsertTunnelPieces does,
	// but keeps the cell's own edge topology rather than the drag-solved one.
	void PrepareEndpointCell(cSC4NetworkCellInfo* cellInfo);

	// The index into a style's per-tile lists (portalExemplarIds,
	// approachExemplarIds) for the portal tile with this sequence index.
	uint8_t StyleExemplarIndex(const Styles::Style& style, uint8_t direction, uint8_t sequenceIndex);

	// Inserts one tunnel piece. For a native style this is the plain insert; for
	// a custom style it swaps the exemplar ID in the tool's vector for the
	// duration of the native call so all other native behaviour is preserved.
	// Returns the new occupant, or null on failure.
	cISC4NetworkOccupant* InsertWithStyle(
		cSC4NetworkTool* tool,
		uint8_t direction,
		uint8_t sequenceIndex,
		cSC4NetworkCellInfo* cellInfo,
		const Styles::Style& style);

	// The cells for the approach pieces of one portal tile, nearest to the
	// portal first. Returns false when one of them is not a straight tile of
	// the portal network that leads to the portal. companion is the other
	// tile of a two-tile portal: the approach tiles connect to its row.
	bool FindApproachCells(
		cSC4NetworkTool* tool,
		const Endpoint& portal,
		const Endpoint* companion,
		uint8_t direction,
		size_t count,
		std::vector<cSC4NetworkCellInfo*>& cellsOut);

	// Installs the hook that gives the approach tiles their T21 lots.
	void InstallHooks();

	// Replaces the occupants of the approach cells with the approach pieces,
	// in the rotation of the portal piece.
	// Each new tile gets its T21 lot when the game removes the old tile.
	void InsertApproachTiles(
		cSC4NetworkTool* tool,
		const std::vector<cSC4NetworkCellInfo*>& cells,
		const cISC4NetworkOccupant* portalOccupant,
		const std::vector<uint32_t>& pieceIds);

	// QueryInterfaces an occupant to the tunnel-occupant interface.
	bool QueryTunnelOccupant(
		cISC4NetworkOccupant* occupant,
		cRZAutoRefCount<cIGZUnknown>& tunnelOccupant);

	// Commits an occupant the way native PlaceNetwork's MarkOccupantsUsable pass
	// does; direct insertion skips that pass. `label` is for log messages only.
	void MarkOccupantUsable(cISC4NetworkOccupant* occupant, const char* label);
}
