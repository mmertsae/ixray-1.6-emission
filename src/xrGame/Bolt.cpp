#include "StdAfx.h"
#include "Bolt.h"
#include "../xrPhysics/PhysicsShell.h"
#include "../xrEngine/xr_level_controller.h"

void CBolt::OnH_A_Chield() 
{
	inherited::OnH_A_Chield();
	CObject* o = H_Parent()->H_Parent();
	if (o)
	{
		SetInitiator(o->ID());
	}
	
}

void CBolt::Throw() 
{
	// eThrow and FastThrow reset m_throw before each new throw.
	if (m_throw || !H_Parent() || !m_fake_missile)
	{
		return;
	}

	CMissile* l_pBolt = m_fake_missile->cast_missile();
	if (!l_pBolt)
	{
		return;
	}

	l_pBolt->set_destroy_time(u32(m_dwDestroyTimeMax/phTimefactor));

	m_throw = true;
	inherited::Throw();
	spawn_fake_missile();
}

bool CBolt::Useful() const
{
	return false;
}

bool CBolt::Action(u16 cmd, u32 flags) 
{
	if (inherited::Action(cmd, flags))
	{
		return true;
	}

	return false;
}

void CBolt::activate_physic_shell()
{
	inherited::activate_physic_shell();
	m_pPhysicsShell->SetAirResistance(.0001f);
}

void CBolt::SetInitiator(u16 id)
{
	m_thrower_id = id;
}

u16	CBolt::Initiator()
{
	return m_thrower_id;
}

void CBolt::FastThrow()
{
	m_constpower = true;
	m_throw = false;

	setup_throw_params(true);
	Throw();
}