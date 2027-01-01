#include "StdAfx.h"

#include "Shell.h"
#include "ShellManager.h"

#include "Level.h"
#include "Weapon.h"
#include "Actor.h"
#include "HUDManager.h"
#include "PhysicsShellHolder.h"
#include "../xrEngine/xr_ioc_cmd.h"
#include "../xrPhysics/PHShell.h"
#include "../xrPhysics/ExtendedGeom.h"
#include "../xrPhysics/PhysicsExternalCommon.h"
#include "../xrEngine/GameMtlLib.h"
#include "../xrEngine/vis_common.h"
#include "../Include/xrRender/RenderVisual.h"

static_assert(CShell::HasExplicitVelocities(ALife::INVALID_OBJECT_ID, 0.f));
static_assert(!CShell::HasExplicitVelocities(ALife::INVALID_OBJECT_ID, 1.f));
static_assert(!CShell::HasExplicitVelocities(1, 0.f));

bool CShell::net_Spawn(CSE_Abstract* e)
{
	auto* ServerShell = smart_cast<CSE_Shell*>(e);
	if (!ServerShell || !inherited::net_Spawn(e))
	{
		return false;
	}

	RefreshPoint = ServerShell->weapon_id != ALife::INVALID_OBJECT_ID;
	const auto Source = RefreshPoint ? ServerShell->weapon_id : Level().ShellManager().TakeSource(ServerShell->s_name, ServerShell->o_Position);
	auto* Object = Source != ALife::INVALID_OBJECT_ID ? Level().Objects.net_Find(Source) : nullptr;
	SourceWeapon = Object ? Object->cast_weapon() : nullptr;

	if (HasExplicitVelocities(ServerShell->weapon_id, ServerShell->eject_speed))
	{
		LinearVelocity = ServerShell->parent_vel;
		AngularVelocity = ServerShell->eject_dir;
	}
	else
	{
		LinearVelocity.random_dir(ServerShell->eject_dir, deg2rad(ServerShell->eject_dispersion_angle));
		LinearVelocity.mul(ServerShell->eject_speed * Random.randF(.8f, 1.2f)).add(ServerShell->parent_vel);
		AngularVelocity.random_dir().mul(Random.randF(10.f, MaxSpin));
	}

	HudEjection = !g_dedicated_server && SourceWeapon && SourceWeapon->H_Parent() == Level().CurrentViewEntity() &&
		SourceWeapon->GetHUDmode() && SourceWeapon->HudItemData();
	// Some HUD models already animate the casing and belt link separately.
	// Keep physical travel and impacts, deferring just the duplicate rendering.
	AnimatedLeadMs = HudEjection && RefreshPoint
		? std::min(READ_IF_EXISTS(pSettings, r_u32, SourceWeapon->HudSection(), "iwp_shell_visual_delay_ms", 0u), 250u)
		: 0u;
	if (HudEjection)
	{
		HudOrigin.sub(ServerShell->o_Position, Device.vCameraPosition);
	}

	CPhysicsShell* Physics = PPhysicsShell();
	Physics->DisableCharacterCollision();
	Physics->SetAirResistance(0.f, 0.f);
	Physics->set_DynamicLimits(default_l_limit, std::max(MaxSpin, AngularVelocity.magnitude()));
	Physics->SetSmall();
	Physics->set_ObjectContactCallback(ContactCallback);
	AudibleImpacts = 0;
	LastImpactTime = 0;
	SpawnTime = Device.dwTimeGlobal;
	NeedEject = true;

	return true;
}

void CShell::UpdateCL()
{
	if (NeedEject)
	{
		Eject();
		NeedEject = false;
	}

	inherited::UpdateCL();

	if (HudEjection)
	{
		// Measure travel relative to the camera so walking does not shorten the HUD pass.
		constexpr float HudDistance = 0.25f;
		const Fvector Offset = Fvector().sub(Position(), Device.vCameraPosition);
		auto* View = Level().CurrentViewEntity();
		auto* Viewer = View ? View->cast_actor() : nullptr;
		HudEjection = Viewer && Viewer->HUDview() && Viewer->g_Alive() &&
			Offset.distance_to_sqr(HudOrigin) < HudDistance * HudDistance;
	}
}

void CShell::renderable_Render()
{
	if (HudEjection && Device.dwTimeGlobal - SpawnTime < AnimatedLeadMs)
	{
		return;
	}
	auto* View = HudEjection ? Level().CurrentViewEntity() : nullptr;
	if (!View || ::Render->phase != IRender_interface::PHASE_NORMAL || ::Render->get_HUD() ||
		!psHUD_Flags.is(HUD_WEAPON | HUD_WEAPON_RT | HUD_WEAPON_RT2 | HUD_DRAW_RT2))
	{
		inherited::renderable_Render();
		return;
	}

	// The HUD view includes camera translation. Reproject the mesh in world coordinates.
	Fmatrix Pose = XFORM();
	Device.transform_world2hud(Pose);

	CObject::renderable_Render();
	::Render->set_HUD(true);
	::Render->set_Object(View->H_Root());
	::Render->set_Transform(&Pose);
	::Render->add_Visual(Visual());
	::Render->set_Transform(&XFORM());
	::Render->set_Object(this);
	::Render->set_HUD(false);
	Visual()->getVisData().hom_frame = Device.dwFrame;
}

void CShell::PH_A_CrPr()
{
}

void CShell::PH_B_CrPr()
{
}

void CShell::net_Relcase(CObject* O)
{
	if (O == SourceWeapon)
	{
		SourceWeapon = nullptr;
	}
	inherited::net_Relcase(O);
}

void CShell::net_Destroy()
{
	Level().ShellManager().Remove(this);
	inherited::net_Destroy();
}

void CShell::ContactCallback(bool& do_collide, bool bo1, dContact& c, SGameMtl* /*material_1*/, SGameMtl* /*material_2*/)
{
	dxGeomUserData* data = retrieveGeomUserData(bo1 ? c.geom.g1 : c.geom.g2);

	if (data == nullptr || data->ph_ref_object == nullptr)
	{
		return;
	}

	CShell* shell = smart_cast<CShell*>(data->ph_ref_object);

	if (shell == nullptr)
	{
		return;
	}

	if (do_collide)
	{
		shell->HudEjection = false;
	}

	// Dampen the first bounce and let low-speed contacts settle.
	c.surface.bounce = 0.35f;
	c.surface.bounce_vel = 0.55f;
	c.surface.mode |= dContactBounce;
}

void CShell::PlaySurfaceImpact(u16 Surface, u16 Casing, Fvector Point, const Fvector& Normal)
{
	const u32 Now = Device.dwTimeGlobal;
	if (AudibleImpacts >= 3 || (AudibleImpacts && Now - LastImpactTime < 85) || getDestroy() || !PPhysicsShell())
	{
		return;
	}

	// The general mass-weighted threshold suppresses small brass impacts.
	Fvector Velocity;
	PHGetLinearVell(Velocity);
	const float Speed = std::abs(Velocity.dotproduct(Normal));
	if (Speed < (AudibleImpacts ? 0.85f : 0.4f))
	{
		return;
	}

	auto* Pair = GMLib.GetMaterialPair(Surface, Casing);
	if (!Pair || Pair->CollideSounds.empty())
	{
		// Preserve the ground type when the casing mesh lacks a sound pair.
		const auto Metal = GMLib.GetMaterialIt("objects\\small_metal_trash");
		if (Metal != GMLib.LastMaterial())
		{
			Pair = GMLib.GetMaterialPair(Surface, u16(Metal - GMLib.FirstMaterial()));
		}
	}
	if (!Pair || Pair->CollideSounds.empty())
	{
		const auto Ground = GMLib.GetMaterialIt("default");
		if (Ground != GMLib.LastMaterial())
		{
			Pair = GMLib.GetMaterialPair(u16(Ground - GMLib.FirstMaterial()), Casing);
		}
	}
	if (!Pair || Pair->CollideSounds.empty())
	{
		return;
	}

	float Volume = std::clamp(Speed * 0.16f, 0.22f, 0.95f) * (AudibleImpacts ? 0.55f : 1.f);
	GET_RANDOM(Pair->CollideSounds).play_no_feedback(nullptr, 0, 0, &Point, &Volume);
	LastImpactTime = Now;
	++AudibleImpacts;
}

void CShell::Eject()
{
	auto* Physics = PPhysicsShell();
	if (!Physics)
	{
		return;
	}

	if (auto* Weapon = SourceWeapon)
	{
		if (auto* Sync = RefreshPoint ? PHGetSyncItem(0) : nullptr)
		{
			SPHNetState State;
			Sync->get_State(State);
			State.position = Weapon->GetShellEjectionPoint(cNameSect(), true);
			State.previous_position = State.position;
			Sync->set_State(State);
			if (HudEjection)
			{
				HudOrigin.sub(State.position, Device.vCameraPosition);
			}
		}

		CObject* Owner = Weapon->H_Root();
		if (!g_dedicated_server && Owner->cast_actor())
		{
			auto* ShellROS = renderable_ROS();
			auto* ActorROS = Owner->renderable_ROS();
			if (ShellROS && ActorROS)
			{
				ShellROS->update_smooth(this);
				std::copy_n(ActorROS->get_luminocity_hemi_cube(), 6, ShellROS->get_luminocity_hemi_cube());
			}
		}
	}

	SourceWeapon = nullptr;
	Physics->Enable();
	Physics->set_LinearVel(LinearVelocity);
	Physics->set_AngularVel(AngularVelocity);
	Level().ShellManager().Push(this);
}
